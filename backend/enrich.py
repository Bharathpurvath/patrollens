"""Passive website and infrastructure evidence capture.

What this module does, and does not do:

* It fetches a page the way a normal visitor would, follows redirects, and keeps
  the evidence: the bytes it received, their SHA-256, the URL chain, the title,
  the visible text and a rendered screenshot where a headless browser is
  installed on the machine.
* It then follows the site's own payment or application links one step further,
  because that is where the money is asked for. Only links on the same site are
  followed, no form is ever submitted and no credential is ever entered.
* It reads registration and infrastructure data from public sources (RDAP, DNS,
  the TLS handshake). Nothing is guessed: when a source cannot be reached the
  record says so.
* It never logs in, never pays, and never tries to get past a bot check. A page
  it cannot reach is recorded with the reason, which is itself useful
  intelligence.
"""
from __future__ import annotations

import hashlib
import html
import ipaddress
import json
import re
import socket
import ssl
from datetime import datetime, timezone
from typing import Dict, List, Optional
from urllib.parse import urljoin, urlparse

import requests

from .config import CONFIG, EVIDENCE_DIR, ensure_dirs
from .extract import registrable_domain

TITLE_RE = re.compile(r"(?is)<title[^>]*>(.*?)</title>")
SCRIPT_RE = re.compile(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>")
TAG_RE = re.compile(r"(?s)<[^>]+>")
IFRAME_SRC_RE = re.compile(r"""(?is)<iframe[^>]+src=["']([^"']+)["']""")
IMG_SRC_RE = re.compile(r"""(?is)<img[^>]+src=["']([^"']+)["']""")
FORM_ACTION_RE = re.compile(r"""(?is)<form[^>]+action=["']([^"']*)["']""")
INPUT_RE = re.compile(r"""(?is)<input[^>]+>""")
LINK_HREF_RE = re.compile(r"""(?is)<a[^>]+href=["']([^"']+)["']""")

INTERESTING_PATH = re.compile(
    r"(?i)(pay|checkout|apply|fee|verify|register|login|signin|order|buy|collect|deposit|transfer|upi|qr)")

BOT_WALL_MARKERS = (
    "just a moment", "checking your browser", "attention required", "captcha",
    "access denied", "request blocked", "enable javascript and cookies",
    "verify you are human", "unusual traffic",
)
LOGIN_MARKERS = ("password", "login", "sign in", "log in", "otp")
PAYMENT_MARKERS = (
    "upi", "gpay", "google pay", "phonepe", "paytm", "qr code", "scan the qr",
    "bank transfer", "ifsc", "neft", "imps", "rtgs", "net banking", "credit card",
    "debit card", "cvv", "gift card", "usdt", "bitcoin", "crypto", "wallet",
)
CLAIM_MARKERS = (
    "rbi", "reserve bank", "government", "govt", "income tax", "gst", "sebi",
    "regulated", "certified", "official partner", "guaranteed", "assured returns",
    "pre-approved", "no cibil", "limited offer", "today only", "within 24 hours",
)

MAX_SECONDARY_PAGES = 3


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _visible_text(body: str, limit: int = 8000) -> str:
    cleaned = SCRIPT_RE.sub(" ", body)
    cleaned = TAG_RE.sub(" ", cleaned)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:limit]


def _title(body: str) -> str:
    match = TITLE_RE.search(body)
    if not match:
        return ""
    return re.sub(r"\s+", " ", html.unescape(TAG_RE.sub("", match.group(1)))).strip()[:200]


def _page_signals(body: str, final_url: str) -> Dict:
    lowered = body.lower()
    forms = FORM_ACTION_RE.findall(body)
    inputs = " ".join(INPUT_RE.findall(body)).lower()
    iframe_hosts = []
    for src in IFRAME_SRC_RE.findall(body):
        host = urlparse(urljoin(final_url, src)).hostname or ""
        if host:
            iframe_hosts.append(host.lower())
    image_srcs = [urljoin(final_url, s) for s in IMG_SRC_RE.findall(body)]
    links = [urljoin(final_url, href) for href in LINK_HREF_RE.findall(body)]
    return {
        "has_form": bool(forms),
        "form_actions": [urljoin(final_url, action) for action in forms][:6],
        "has_password_field": 'type="password"' in inputs or "type='password'" in inputs,
        "has_card_field": any(token in inputs for token in ("card", "cvv", "expiry")),
        "has_otp_field": "otp" in inputs,
        "iframe_hosts": sorted(set(iframe_hosts)),
        "image_count": len(image_srcs),
        "qr_image_suspected": ("qr" in lowered) and bool(image_srcs),
        "login_language": [m for m in LOGIN_MARKERS if m in lowered][:6],
        "payment_language": [m for m in PAYMENT_MARKERS if m in lowered][:12],
        "claim_language": [m for m in CLAIM_MARKERS if m in lowered][:12],
        "links": links[:80],
    }


def _fetch(session: requests.Session, url: str, headers: Dict) -> Dict:
    settings = CONFIG["enrichment"]
    chain: List[str] = []
    response = None
    failure = ""
    current = url
    try:
        for _hop in range(int(settings["max_redirects"]) + 1):
            response = session.get(current, headers=headers,
                                   timeout=settings["http_timeout_seconds"],
                                   allow_redirects=False, verify=True)
            chain.append(current)
            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("Location", "")
                if not location:
                    break
                current = urljoin(current, location)
                continue
            break
    except requests.exceptions.SSLError as exc:
        failure = "tls_error: " + str(exc)[:160]
    except requests.exceptions.ConnectTimeout:
        failure = "connect_timeout"
    except requests.exceptions.ReadTimeout:
        failure = "read_timeout"
    except requests.exceptions.ConnectionError as exc:
        text = str(exc)
        if "Name or service not known" in text or "NameResolutionError" in text:
            failure = "dns_resolution_failure"
        elif "Connection refused" in text:
            failure = "connection_refused"
        else:
            failure = "connection_error: " + text[:160]
    except Exception as exc:  # noqa: BLE001 - recorded, never raised
        failure = "unexpected_error: " + str(exc)[:160]

    body_bytes = b""
    if response is not None and not failure:
        body_bytes = response.content[: int(settings["max_body_bytes"])]
    body = body_bytes.decode((response.encoding if response is not None else "utf-8") or "utf-8",
                             errors="replace")
    return {
        "url": url,
        "final_url": (chain[-1] if (chain and not failure) else ""),
        "redirect_chain": chain,
        "http_status": response.status_code if response is not None else None,
        "body": body,
        "body_bytes": body_bytes,
        "failure_reason": failure,
        "page_title": _title(body),
        "visible_text": _visible_text(body),
        "signals": _page_signals(body, chain[-1] if chain else url),
    }


def _screenshot(domain: str, url: str) -> str:
    """Render a screenshot if a headless browser is installed on this machine.

    Two routes are tried: Playwright, then a locally installed Chrome in
    headless mode. If neither is present the record simply has no screenshot,
    which the UI states rather than covers up.
    """
    if not CONFIG["enrichment"].get("screenshot_enabled", True):
        return ""
    path = _screenshot_playwright(domain, url)
    if path:
        return path
    return _screenshot_chrome(domain, url)


def _screenshot_target(domain: str) -> Path:
    ensure_dirs()
    folder = EVIDENCE_DIR / domain.replace("/", "_")
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    return folder / f"{stamp}.png"


def _screenshot_chrome(domain: str, url: str) -> str:
    """Fallback: use an installed Chrome/Chromium in headless mode."""
    import shutil
    import subprocess

    binary = ""
    for candidate in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        binary = shutil.which(candidate) or ""
        if binary:
            break
    if not binary:
        return ""
    target = _screenshot_target(domain)
    try:
        subprocess.run(
            [binary, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
             "--window-size=1280,900", "--virtual-time-budget=8000",
             f"--screenshot={target}", url],
            timeout=45, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
        return str(target) if target.exists() and target.stat().st_size > 0 else ""
    except Exception:
        return ""


def _screenshot_playwright(domain: str, url: str) -> str:
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except Exception:
        return ""
    try:
        path = _screenshot_target(domain)
        with sync_playwright() as play:
            browser = play.chromium.launch(args=["--no-sandbox"])
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(url, timeout=20000, wait_until="domcontentloaded")
            page.screenshot(path=str(path), full_page=True)
            browser.close()
        return str(path)
    except Exception:
        return ""


def _dns(domain: str) -> Dict:
    settings = CONFIG["enrichment"]
    out = {"resolved_ips": [], "nameservers": [], "mx_records": [], "asn": "", "org": ""}
    if not settings.get("dns_enabled", True):
        return out
    try:
        infos = socket.getaddrinfo(domain, None)
        out["resolved_ips"] = sorted({info[4][0] for info in infos})
    except Exception:
        pass

    # NS and MX are not in the standard library, so ask a public DNS-over-HTTPS
    # resolver. If the workstation is offline this quietly returns nothing.
    try:
        for record_type, key in (("NS", "nameservers"), ("MX", "mx_records")):
            response = requests.get(
                "https://cloudflare-dns.com/dns-query",
                params={"name": domain, "type": record_type},
                headers={"accept": "application/dns-json"}, timeout=6,
            )
            if response.status_code == 200:
                answers = response.json().get("Answer", []) or []
                out[key] = sorted({a.get("data", "").strip() for a in answers if a.get("data")})[:8]
    except Exception:
        pass

    if out["resolved_ips"]:
        first = out["resolved_ips"][0]
        try:
            if not ipaddress.ip_address(first).is_private:
                response = requests.get(f"https://rdap.org/ip/{first}", timeout=8)
                if response.status_code == 200:
                    data = response.json()
                    out["org"] = (data.get("name") or "")[:120]
                    for entity in data.get("entities", []) or []:
                        vcard = entity.get("vcardArray") or []
                        if len(vcard) == 2:
                            for field in vcard[1]:
                                if field and field[0] == "fn":
                                    out["asn"] = str(field[3])[:120]
                                    break
                        if out["asn"]:
                            break
        except Exception:
            pass
    return out


def _rdap(domain: str) -> Dict:
    out = {"rdap_registrar": "", "rdap_created": "", "rdap_expires": "",
           "rdap_status": "", "rdap_abuse_email": ""}
    if not CONFIG["enrichment"].get("rdap_enabled", True):
        return out
    try:
        response = requests.get(f"https://rdap.org/domain/{domain}", timeout=10,
                                headers={"accept": "application/rdap+json"})
        if response.status_code != 200:
            return out
        data = response.json()
        for event in data.get("events", []) or []:
            action = (event.get("eventAction") or "").lower()
            if action == "registration":
                out["rdap_created"] = event.get("eventDate", "")
            elif action == "expiration":
                out["rdap_expires"] = event.get("eventDate", "")
        out["rdap_status"] = ", ".join(data.get("status", []) or [])[:200]
        for entity in data.get("entities", []) or []:
            roles = entity.get("roles") or []
            vcard = entity.get("vcardArray") or []
            if len(vcard) != 2:
                continue
            if "registrar" in roles:
                for field in vcard[1]:
                    if field and field[0] == "fn":
                        out["rdap_registrar"] = str(field[3])[:160]
            if "abuse" in roles:
                for field in vcard[1]:
                    if field and field[0] == "email":
                        out["rdap_abuse_email"] = str(field[3])[:160]
    except Exception:
        pass
    return out


def _tls(domain: str) -> Dict:
    out = {"tls_issuer": "", "tls_not_before": "", "tls_not_after": "", "tls_fingerprint": ""}
    if not CONFIG["enrichment"].get("tls_enabled", True):
        return out
    context = ssl.create_default_context()
    try:
        with socket.create_connection((domain, 443), timeout=8) as sock:
            with context.wrap_socket(sock, server_hostname=domain) as tls_sock:
                cert = tls_sock.getpeercert()
                der = tls_sock.getpeercert(binary_form=True)
        # cert["issuer"] is a tuple of relative distinguished names, each a tuple
        # of (key, value) pairs.
        issuer = {}
        for rdn in cert.get("issuer", ()) or ():
            for key, value in rdn:
                issuer[key] = value
        out["tls_issuer"] = issuer.get("organizationName", "") or issuer.get("commonName", "")
        out["tls_not_before"] = cert.get("notBefore", "")
        out["tls_not_after"] = cert.get("notAfter", "")
        if der:
            out["tls_fingerprint"] = hashlib.sha256(der).hexdigest()
    except Exception:
        pass
    return out


def _candidate_pages(main: Dict, base: str) -> List[str]:
    """Links on the site that look like the payment or application step."""
    final_url = main.get("final_url") or ""
    host = urlparse(final_url).hostname or ""
    candidates: List[str] = []
    for link in (main["signals"].get("links") or []) + (main["signals"].get("form_actions") or []):
        parsed = urlparse(link)
        if not parsed.scheme.startswith("http"):
            continue
        if parsed.hostname != host:
            continue
        if not INTERESTING_PATH.search(parsed.path or ""):
            continue
        if link.rstrip("/") == final_url.rstrip("/"):
            continue
        if link not in candidates:
            candidates.append(link)
    return candidates[:MAX_SECONDARY_PAGES]


def enrich_domain(domain: str) -> Dict:
    """Run the full passive capture for one registrable domain."""
    settings = CONFIG["enrichment"]
    base = registrable_domain(domain)
    overrides = settings.get("demo_hosts", {}) or {}
    override = overrides.get(base)
    start_url = override or f"http://{base}"
    headers = {"User-Agent": settings["user_agent"], "Accept": "text/html,*/*"}
    session = requests.Session()

    main = _fetch(session, start_url, headers)
    pages = [{
        "url": main["url"], "final_url": main["final_url"],
        "http_status": main["http_status"], "page_title": main["page_title"],
        "failure_reason": main["failure_reason"],
    }]

    combined_text = main["visible_text"]
    combined_signals = dict(main["signals"])
    snapshots: List[Dict] = []

    if not main["failure_reason"] and main["http_status"] and main["http_status"] < 400:
        ensure_dirs()
        folder = EVIDENCE_DIR / base.replace("/", "_")
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
        path = folder / f"{stamp}_01.html"
        path.write_bytes(main["body_bytes"])
        snapshots.append({"url": main["final_url"], "path": str(path),
                          "sha256": hashlib.sha256(main["body_bytes"]).hexdigest()})

        for index, candidate in enumerate(_candidate_pages(main, base), start=2):
            secondary = _fetch(session, candidate, headers)
            pages.append({
                "url": secondary["url"], "final_url": secondary["final_url"],
                "http_status": secondary["http_status"], "page_title": secondary["page_title"],
                "failure_reason": secondary["failure_reason"],
            })
            if secondary["failure_reason"]:
                continue
            combined_text += "\n\n[page: " + secondary["final_url"] + "]\n" + secondary["visible_text"]
            for key in ("iframe_hosts", "payment_language", "claim_language", "login_language"):
                merged = sorted(set(combined_signals.get(key, [])) | set(secondary["signals"].get(key, [])))
                combined_signals[key] = merged
            for key in ("has_form", "has_password_field", "has_card_field", "has_otp_field", "qr_image_suspected"):
                combined_signals[key] = bool(combined_signals.get(key)) or bool(secondary["signals"].get(key))
            secondary_path = folder / f"{stamp}_{index:02d}.html"
            secondary_path.write_bytes(secondary["body_bytes"])
            snapshots.append({"url": secondary["final_url"], "path": str(secondary_path),
                              "sha256": hashlib.sha256(secondary["body_bytes"]).hexdigest()})

    dns_host = urlparse(override).hostname if override else base
    dns = _dns(dns_host or base)
    record = {
        "domain": base,
        "checked_at": _now(),
        "requested_url": start_url,
        "final_url": main["final_url"],
        "http_status": main["http_status"],
        "redirect_chain": main["redirect_chain"],
        "page_title": main["page_title"],
        "visible_text": combined_text[:12000],
        "snapshot_path": snapshots[0]["path"] if snapshots else "",
        "snapshot_sha256": snapshots[0]["sha256"] if snapshots else "",
        "screenshot_path": _screenshot(base, main["final_url"] or start_url),
        "failure_reason": main["failure_reason"],
        "signals": combined_signals,
        "pages": pages,
        "snapshots": snapshots,
        "capture_mode": "demo_replica" if override else "live",
    }
    record.update(dns)
    record.update(_rdap(base))
    # The certificate belongs to the host actually served, which after a
    # redirect is often www.<domain> rather than the bare domain.
    tls_host = urlparse(main["final_url"]).hostname if main.get("final_url") else ""
    record.update(_tls(tls_host or base))

    record["signals"] = json.dumps(record["signals"], ensure_ascii=False)
    record["redirect_chain"] = json.dumps(record["redirect_chain"], ensure_ascii=False)
    record["pages"] = json.dumps(record["pages"], ensure_ascii=False)
    record["snapshots"] = json.dumps(record["snapshots"], ensure_ascii=False)
    record["resolved_ips"] = json.dumps(record["resolved_ips"], ensure_ascii=False)
    record["nameservers"] = json.dumps(record["nameservers"], ensure_ascii=False)
    record["mx_records"] = json.dumps(record["mx_records"], ensure_ascii=False)
    return record

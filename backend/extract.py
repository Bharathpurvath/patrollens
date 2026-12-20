"""Deterministic cyber-indicator extraction.

The problem statement asks for a combination of keyword patterns, NLP and local
LLM extraction. This module is the deterministic half: it always runs, it is
auditable rule by rule, and it keeps the character offsets of every hit so an
indicator can be traced back to the exact sentence in the complaint it came from.

An optional LLM pass (backend/llm.py) can add indicators the rules miss; those
rows are stored with extractor='llm' so a reviewer can see which is which.
"""
from __future__ import annotations

import re
from typing import Dict, Iterable, List, Tuple
from urllib.parse import urlparse

# --------------------------------------------------------------------------- #
# Patterns
# --------------------------------------------------------------------------- #

URL_RE = re.compile(
    r"""(?ix)
    \b(?:
        https?://[^\s<>"'\)\]\},]+
      | www\.[^\s<>"'\)\]\},]+
      | (?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+
        (?:com|in|net|org|co|io|xyz|top|site|online|shop|store|live|app|info|biz|club|vip|cc|tk|ml|ga|cf|gq|ru|cn|me|link|click|icu|buzz|cyou|rest|pro|fit|life|world|today|space|website|fun|monster|support)
        (?:/[^\s<>"'\)\]\},]*)?
    )""",
)

IG_RE = re.compile(r"(?i)\b(?:https?://)?(?:www\.)?instagram\.com/([A-Za-z0-9_.]{2,30})")
FB_RE = re.compile(
    r"(?i)\b(?:https?://)?(?:www\.|m\.|web\.)?(?:facebook\.com|fb\.com|fb\.me)/"
    r"([A-Za-z0-9_.\-/]{2,60}|profile\.php\?id=\d+)"
)
TG_RE = re.compile(r"(?i)\b(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me|telegram\.dog)/(?:joinchat/)?([A-Za-z0-9_+\-]{3,40})")
TG_HANDLE_RE = re.compile(r"(?<![\w.])@([A-Za-z][A-Za-z0-9_]{3,31})\b")
WA_LINK_RE = re.compile(r"(?i)\b(?:https?://)?(?:api\.)?(?:wa\.me|chat\.whatsapp\.com|whatsapp\.com)/[^\s<>\"']+")
WA_PHONE_RE = re.compile(r"(?i)\bwhatsapp[^\d]{0,15}(\+?\d[\d\s\-]{7,14}\d)")

EMAIL_RE = re.compile(r"(?i)\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,24}\b")

# UPI virtual payment addresses: localpart@handle with no dot in the handle.
UPI_RE = re.compile(r"(?i)\b([a-z0-9._\-]{2,60})@([a-z][a-z0-9]{2,20})\b")
UPI_HANDLES = {
    "okhdfcbank", "okicici", "oksbi", "okaxis", "ybl", "ibl", "axl", "paytm",
    "apl", "upi", "hdfcbank", "icici", "sbi", "axisbank", "kotak", "yesbank",
    "airtel", "jio", "fbl", "idfcbank", "indus", "pnb", "barodampay", "unionbank",
    "cnrb", "federal", "rbl", "dbs", "slice", "naviaxis", "superyes", "timecosmos",
}

PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s\-]?)?([6-9]\d{4}[\s\-]?\d{5})(?!\d)")

BTC_RE = re.compile(r"\b(?:bc1[a-z0-9]{25,62}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})\b")
ETH_RE = re.compile(r"\b0x[a-fA-F0-9]{40}\b")
TRX_RE = re.compile(r"\bT[1-9A-HJ-NP-Za-km-z]{33}\b")

PAYMENT_LINK_RE = re.compile(
    r"(?i)\b(?:https?://)?(?:"
    r"(?:rzp\.io|razorpay\.me|paytm\.me|instamojo\.com|imjo\.in|cashfree\.com|"
    r"billdesk\.com|ccavenue\.com|payu\.in|phonepe\.me|bharatpe\.com|"
    r"upi://pay|pay\.google\.com|amazonpay\.in|mobikwik\.com|freecharge\.in)"
    r")[^\s<>\"']*"
)

GIFT_CARD_RE = re.compile(r"(?i)\b(gift\s?card|google\s?play\s?(?:code|card)|amazon\s?(?:gift|pay)\s?(?:card|code)|voucher code|steam\s?(?:card|wallet))\b")

# Words that make a nearby @handle likely to be a Telegram handle rather than
# an email local part or a random mention.
TG_CONTEXT = ("telegram", "tg", "t.me")

DOMAIN_RE = re.compile(
    r"(?i)\b((?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+(?:com|in|net|org|co|io|xyz|top|site|online|shop|store|live|app|info|biz|club|vip|cc|tk|ml|ga|cf|gq|ru|cn|me|link|click|icu|buzz|cyou|rest|pro|fit|life|world|today|space|website|fun|monster|support))\b"
)

MULTI_PART_TLDS = {
    "co.in", "co.uk", "org.in", "net.in", "ac.in", "gov.in", "nic.in", "com.au",
    "co.jp", "com.sg", "co.za", "com.br", "org.uk", "gov.uk",
}

SNIPPET_WINDOW = 90

# Hosts that carry an indicator but are never themselves the suspect. An
# Instagram profile URL is an indicator about instagram.com's user, not a
# website to investigate.
PLATFORM_HOSTS = {
    "instagram.com", "facebook.com", "fb.com", "fb.me", "m.facebook.com",
    "t.me", "telegram.me", "telegram.dog", "wa.me", "whatsapp.com",
    "chat.whatsapp.com", "api.whatsapp.com", "youtube.com", "youtu.be",
    "twitter.com", "x.com", "linkedin.com", "google.com", "google.co.in",
    "play.google.com", "amazon.in", "amazon.com", "flipkart.com",
    "paytm.com", "phonepe.com", "razorpay.com",
}

FREE_MAIL = {
    "gmail.com", "yahoo.com", "yahoo.co.in", "outlook.com", "hotmail.com",
    "rediffmail.com", "protonmail.com", "icloud.com", "aol.com",
}


def _snippet(text: str, start: int, end: int) -> str:
    lo = max(0, start - SNIPPET_WINDOW)
    hi = min(len(text), end + SNIPPET_WINDOW)
    return ("…" if lo else "") + text[lo:hi].strip() + ("…" if hi < len(text) else "")


def registrable_domain(host: str) -> str:
    """Return the registrable domain (last two labels, or three for known ccTLD
    second-level registrations such as co.in)."""
    host = (host or "").lower().strip(".")
    if not host or "." not in host:
        return host
    parts = host.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in MULTI_PART_TLDS:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def host_of(url: str) -> str:
    candidate = url.strip()
    if not re.match(r"(?i)^https?://", candidate):
        candidate = "http://" + candidate
    try:
        return (urlparse(candidate).hostname or "").lower()
    except ValueError:
        return ""


def _is_platform(domain: str) -> bool:
    return domain in PLATFORM_HOSTS or registrable_domain(domain) in PLATFORM_HOSTS


def _add(out: List[Dict], seen: set, kind: str, value: str, normalized: str,
         start: int, end: int, text: str, confidence: float = 0.9,
         extractor: str = "rules") -> None:
    key = (kind, normalized)
    if not normalized or key in seen:
        return
    seen.add(key)
    out.append({
        "kind": kind,
        "value": value,
        "normalized": normalized,
        "char_start": start,
        "char_end": end,
        "snippet": _snippet(text, start, end),
        "confidence": confidence,
        "extractor": extractor,
    })


def extract_indicators(text: str) -> List[Dict]:
    """Extract cyber indicators from one complaint's free text."""
    out: List[Dict] = []
    seen: set = set()
    if not text:
        return out
    lowered = text.lower()

    # URLs and the domains inside them.
    for match in URL_RE.finditer(text):
        raw = match.group(0).rstrip(".,;:!?)'\"")
        host = host_of(raw)
        if not host or "." not in host:
            continue
        scheme = "https" if raw.lower().startswith("https://") else "http"
        if re.match(r"(?i)^www\.", raw):
            raw = scheme + "://" + raw
        dom = registrable_domain(host)
        if _is_platform(dom):
            continue
        _add(out, seen, "url", raw, raw.lower().rstrip("/"), match.start(), match.end(), text, 0.95)
        _add(out, seen, "domain", dom, dom, match.start(), match.end(), text, 0.95)

    # Bare domains that were not part of a URL.
    for match in DOMAIN_RE.finditer(text):
        dom = registrable_domain(match.group(1))
        if _is_platform(dom):
            continue
        _add(out, seen, "domain", dom, dom, match.start(), match.end(), text, 0.8)

    # Platform handles.
    for match in IG_RE.finditer(text):
        handle = match.group(1).lower().strip(".")
        if handle in {"p", "reel", "explore", "stories", "accounts"}:
            continue
        _add(out, seen, "instagram", "@" + handle, handle, match.start(), match.end(), text, 0.95)
    for match in FB_RE.finditer(text):
        handle = match.group(1).lower().strip("/")
        _add(out, seen, "facebook", handle, handle, match.start(), match.end(), text, 0.9)
    for match in TG_RE.finditer(text):
        handle = match.group(1).lower().lstrip("@")
        _add(out, seen, "telegram", "@" + handle, handle, match.start(), match.end(), text, 0.95)
    for match in WA_LINK_RE.finditer(text):
        raw = match.group(0)
        _add(out, seen, "whatsapp", raw, raw.lower(), match.start(), match.end(), text, 0.95)
    for match in WA_PHONE_RE.finditer(text):
        digits = re.sub(r"\D", "", match.group(1))
        if len(digits) >= 10:
            norm = "+91" + digits[-10:]
            _add(out, seen, "phone", match.group(1).strip(), norm, match.start(), match.end(), text, 0.85)

    # Bare @handles, only when the surrounding sentence is about Telegram.
    for match in TG_HANDLE_RE.finditer(text):
        window = lowered[max(0, match.start() - 120): match.end() + 120]
        if any(token in window for token in TG_CONTEXT):
            handle = match.group(1).lower()
            _add(out, seen, "telegram", "@" + handle, handle, match.start(), match.end(), text, 0.75)

    # Email addresses (dotted handle) then UPI IDs (undotted handle).
    for match in EMAIL_RE.finditer(text):
        raw = match.group(0).lower()
        _add(out, seen, "email", raw, raw, match.start(), match.end(), text, 0.95)
    email_spans = [(m.start(), m.end()) for m in EMAIL_RE.finditer(text)]
    for match in UPI_RE.finditer(text):
        if any(lo <= match.start() < hi for lo, hi in email_spans):
            continue
        handle = match.group(2).lower()
        if handle not in UPI_HANDLES:
            continue
        raw = match.group(0).lower()
        _add(out, seen, "upi", raw, raw, match.start(), match.end(), text, 0.9)

    # Phone numbers.
    for match in PHONE_RE.finditer(text):
        digits = re.sub(r"\D", "", match.group(0))
        if len(digits) < 10:
            continue
        norm = "+91" + digits[-10:]
        _add(out, seen, "phone", match.group(0).strip(), norm, match.start(), match.end(), text, 0.85)

    # Payment links, wallets and gift cards.
    for match in PAYMENT_LINK_RE.finditer(text):
        raw = match.group(0)
        _add(out, seen, "payment_link", raw, raw.lower(), match.start(), match.end(), text, 0.9)
    for match in BTC_RE.finditer(text):
        _add(out, seen, "crypto", match.group(0), match.group(0), match.start(), match.end(), text, 0.85)
    for match in ETH_RE.finditer(text):
        _add(out, seen, "crypto", match.group(0), match.group(0).lower(), match.start(), match.end(), text, 0.85)
    for match in TRX_RE.finditer(text):
        _add(out, seen, "crypto", match.group(0), match.group(0), match.start(), match.end(), text, 0.8)
    for match in GIFT_CARD_RE.finditer(text):
        _add(out, seen, "payment_mode_text", match.group(0).lower(),
             match.group(0).lower(), match.start(), match.end(), text, 0.7)

    return out


# --------------------------------------------------------------------------- #
# Look-alike generation (typo-squat, homoglyph, TLD swap)
# --------------------------------------------------------------------------- #

HOMOGLYPHS = {
    "a": ["4", "@"], "e": ["3"], "i": ["1", "l"], "l": ["1", "i"], "o": ["0"],
    "s": ["5", "$"], "g": ["9"], "b": ["6"], "t": ["7"],
}

POPULAR_TLDS = ["com", "in", "co.in", "net", "org", "xyz", "top", "site", "online", "shop", "live", "info"]


def _split_domain(domain: str) -> Tuple[str, str]:
    base = registrable_domain(domain)
    if "." not in base:
        return base, ""
    label, _, tld = base.rpartition(".")
    if base.count(".") >= 2:  # e.g. co.in
        parts = base.split(".")
        label = ".".join(parts[:-2]) or parts[0]
        tld = ".".join(parts[-2:])
    return label, tld


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(
                previous[j] + 1,
                current[j - 1] + 1,
                previous[j - 1] + (ca != cb),
            ))
        previous = current
    return previous[-1]


def label_similarity(domain: str, known: str) -> Tuple[bool, str, int]:
    """Compare two registrable domains by their label text.

    Returns (is_similar, technique, edit_distance). This catches impersonation
    in the direction the candidate generator cannot: a new domain that contains
    a known brand plus extra words (kavipay-secure-login.in vs kavipay.in).
    """
    label_a, tld_a = _split_domain(domain)
    label_b, tld_b = _split_domain(known)
    if not label_a or not label_b or label_a == label_b:
        return (False, "", 0)
    tokens_a = set(re.split(r"[-.]", label_a))
    tokens_b = set(re.split(r"[-.]", label_b))
    distance = _levenshtein(label_a, label_b)
    if distance <= 2:
        return (True, "typo_squat", distance)
    if label_b in tokens_a or label_a in tokens_b:
        return (True, "brand_in_label", distance)
    if distance <= 3 and (label_a.startswith(label_b) or label_b.startswith(label_a)):
        return (True, "prefix_variant", distance)
    return (False, "", distance)


def lookalikes(domain: str, known: Iterable[str]) -> List[Tuple[str, str, str]]:
    """Generate candidate look-alike domains and return matches against `known`.

    Returns a list of (known_domain, variant, technique).
    """
    base = registrable_domain(domain)
    label, tld = _split_domain(base)
    if not label:
        return []
    known_set = {registrable_domain(k) for k in known}
    candidates: Dict[str, str] = {}

    # TLD swaps: same label, different suffix.
    for other_tld in POPULAR_TLDS:
        candidate = f"{label}.{other_tld}"
        if candidate != base:
            candidates.setdefault(candidate, "tld_swap")

    # Hyphenation and common prefixes/suffixes used to impersonate.
    for affix in ("-secure", "-login", "-verify", "-kyc", "-support", "-official", "-india", "-pay"):
        candidates.setdefault(f"{label}{affix}.{tld}", "affix")
        candidates.setdefault(f"{affix.lstrip('-')}-{label}.{tld}", "affix")

    # Character substitutions (homoglyphs) and deletions/duplications.
    for index, char in enumerate(label):
        for replacement in HOMOGLYPHS.get(char, []):
            variant = label[:index] + replacement + label[index + 1:]
            candidates.setdefault(f"{variant}.{tld}", "homoglyph")
        variant = label[:index] + label[index + 1:]
        if len(variant) >= 4:
            candidates.setdefault(f"{variant}.{tld}", "omission")
        variant = label[:index] + char + label[index:]
        candidates.setdefault(f"{variant}.{tld}", "duplication")

    # Adjacent transposition.
    for index in range(len(label) - 1):
        variant = label[:index] + label[index + 1] + label[index] + label[index + 2:]
        candidates.setdefault(f"{variant}.{tld}", "transposition")

    hits = []
    for candidate, technique in candidates.items():
        if candidate in known_set and candidate != base:
            hits.append((candidate, technique))

    # Then compare this domain's label against every known label.
    for known_domain in known_set:
        if known_domain == base:
            continue
        similar, technique, _distance = label_similarity(base, known_domain)
        if similar:
            hits.append((known_domain, technique))
    return hits

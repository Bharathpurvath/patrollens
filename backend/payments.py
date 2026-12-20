"""Payment-mode detection and payment red-flag scoring.

Two separate things happen here:

1. Detection. What does the page publicly say about how it takes money? UPI
   IDs, a QR code, a personal bank account, a gateway, crypto, gift cards.
2. Judgement. The problem statement lists fifteen payment red flags. Each one is
   a rule with a configurable weight and a written reason, so an officer can see
   why a score moved.

A flag that cannot apply is excluded from the denominator. A site with no
payment gateway cannot be judged on gateway mismatch; counting that as a pass
would quietly deflate every score. The percentage is the weighted share of the
flags that were actually applicable.

Nothing here makes a payment or touches a payment interface. It reads text.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional

from .config import CONFIG
from .extract import GIFT_CARD_RE, UPI_RE, UPI_HANDLES, registrable_domain

IFSC_RE = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")
ACCOUNT_RE = re.compile(r"(?i)\b(?:a/c|account(?:\s*(?:no|number))?)[^\d]{0,12}(\d{9,18})\b")
BENEFICIARY_RE = re.compile(r"(?i)beneficiar(?:y|ies)[^:\n]{0,20}[:\-]\s*([A-Z][A-Za-z .]{2,40})")
PERSONAL_ACCOUNT_RE = re.compile(r"(?i)\b(personal|savings)\s+account\b")
CRYPTO_WORD_RE = re.compile(r"(?i)\b(usdt|trc20|bitcoin|btc|ethereum|eth|crypto|wallet address)\b")
QR_RE = re.compile(r"(?i)\b(qr\s*code|scan\s+(?:the\s+)?qr|scan\s+to\s+pay)\b")
CARD_RE = re.compile(r"(?i)\b(cvv|card number|debit card|credit card|expiry date)\b")
NETBANK_RE = re.compile(r"(?i)\b(net\s?banking|internet banking)\b")
BANK_RE = re.compile(r"(?i)\b(neft|imps|rtgs|bank transfer|ifsc)\b")
WALLET_RE = re.compile(r"(?i)\b(paytm|phonepe|phone pe|amazon pay|mobikwik|freecharge)\b")
INTL_RE = re.compile(r"(?i)\b(swift|wire transfer|western union|paypal|international payment)\b")

GATEWAYS = {
    "razorpay": "razorpay.com",
    "payu": "payu.in",
    "cashfree": "cashfree.com",
    "instamojo": "instamojo.com",
    "ccavenue": "ccavenue.com",
    "billdesk": "billdesk.com",
    "stripe": "stripe.com",
    "paypal": "paypal.com",
    "paytm": "paytm.com",
    "phonepe": "phonepe.com",
    "easebuzz": "easebuzz.in",
}

KNOWN_PAYMENT_HOSTS = {
    "razorpay.com", "payu.in", "cashfree.com", "instamojo.com", "ccavenue.com",
    "billdesk.com", "stripe.com", "paypal.com", "paytm.com", "phonepe.com",
    "easebuzz.in", "google.com", "amazon.in", "amazon.com",
}

FLAG_ORDER = [
    "p01_anonymous_transfer",
    "p02_personal_account",
    "p03_third_party_beneficiary",
    "p04_upi_entity_mismatch",
    "p05_multiple_upi_identifiers",
    "p06_payment_link_unknown_domain",
    "p07_unidentified_gateway",
    "p08_unauthorised_gateway",
    "p09_gateway_domain_mismatch",
    "p10_payment_page_other_domain",
    "p11_crypto_only",
    "p12_gift_card_payment",
    "p13_qr_without_beneficiary",
    "p14_mode_inconsistent_with_business",
    "p15_payment_identifier_changed",
]

MODE_LABELS = {
    "upi": "UPI",
    "upi_qr": "UPI QR code",
    "beneficiary_name": "Beneficiary name",
    "personal_account": "Personal account",
    "bank_transfer": "Bank transfer",
    "card": "Card",
    "net_banking": "Net banking",
    "wallet": "Wallet",
    "payment_gateway": "Payment gateway",
    "embedded_frame": "Embedded payment frame",
    "crypto": "Crypto",
    "gift_card": "Gift card",
    "payment_link": "Payment link",
    "international": "International transfer",
}


def _weights() -> Dict[str, float]:
    return CONFIG.get("payment_flags", {}) or {}


def _sentence(text: str, index: int) -> str:
    start = max(0, text.rfind(".", 0, index) + 1)
    end = text.find(".", index)
    end = len(text) if end == -1 else end + 1
    return text[start:end].strip()[:280]


def _first_sentence(text: str, pattern) -> str:
    match = pattern.search(text)
    if not match:
        return ""
    return _sentence(text, match.start())


def detect_payment_modes(page_text: str, signals: Dict, indicators: List[Dict],
                         domain: str) -> List[Dict]:
    """Collect payment-related facts from page text, page structure and complaints."""
    findings: List[Dict] = []
    seen = set()

    def add(mode: str, value: str, evidence: str, detail: str = "") -> None:
        key = (mode, (value or "").lower())
        if key in seen:
            return
        seen.add(key)
        findings.append({"mode": mode, "value": value, "evidence": evidence[:300], "detail": detail})

    text = page_text or ""

    for match in UPI_RE.finditer(text):
        if match.group(2).lower() not in UPI_HANDLES:
            continue
        add("upi", match.group(0).lower(), _sentence(text, match.start()))

    for match in BENEFICIARY_RE.finditer(text):
        add("beneficiary_name", match.group(1).strip(), _sentence(text, match.start()))

    if QR_RE.search(text) or (signals or {}).get("qr_image_suspected"):
        add("upi_qr", "QR code displayed", _first_sentence(text, QR_RE) or "QR image on the page")

    for match in IFSC_RE.finditer(text):
        add("bank_transfer", "IFSC " + match.group(1), _sentence(text, match.start()))
    for match in ACCOUNT_RE.finditer(text):
        add("bank_transfer", "A/c " + match.group(1), _sentence(text, match.start()))
    if BANK_RE.search(text):
        add("bank_transfer", "NEFT/IMPS mentioned", _first_sentence(text, BANK_RE))
    if PERSONAL_ACCOUNT_RE.search(text):
        add("personal_account", "Personal/savings account", _first_sentence(text, PERSONAL_ACCOUNT_RE))

    if CARD_RE.search(text):
        add("card", "Card details requested", _first_sentence(text, CARD_RE))
    if NETBANK_RE.search(text):
        add("net_banking", "Net banking", _first_sentence(text, NETBANK_RE))
    if WALLET_RE.search(text):
        add("wallet", _first_sentence(text, WALLET_RE)[:40], _first_sentence(text, WALLET_RE))
    if INTL_RE.search(text):
        add("international", "International transfer", _first_sentence(text, INTL_RE))

    lowered = text.lower()
    for name, gateway_domain in GATEWAYS.items():
        if name in lowered:
            add("payment_gateway", name.title(),
                _first_sentence(text, re.compile(re.escape(name), re.I)), gateway_domain)

    for host in (signals or {}).get("iframe_hosts", []) or []:
        add("embedded_frame", host, "Embedded iframe on the payment page", host)

    for match in CRYPTO_WORD_RE.finditer(text):
        add("crypto", match.group(0).lower(), _sentence(text, match.start()))
    for match in GIFT_CARD_RE.finditer(text):
        add("gift_card", match.group(0).lower(), _sentence(text, match.start()))

    for indicator in indicators or []:
        kind = indicator.get("kind")
        if kind == "upi":
            add("upi", indicator["normalized"], "Reported in complaint text", "complaint")
        elif kind == "crypto":
            add("crypto", indicator["normalized"], "Reported in complaint text", "complaint")
        elif kind == "payment_link":
            add("payment_link", indicator["normalized"], "Reported in complaint text", "complaint")

    return findings


def evaluate_payment_flags(findings: List[Dict], page_text: str, domain: str,
                           intel: Optional[Dict], history: List[Dict],
                           business_claims: List[str]) -> Dict:
    """Apply the fifteen payment red flags and return a weighted score."""
    weights = _weights()
    by_mode: Dict[str, List[Dict]] = {}
    for finding in findings:
        by_mode.setdefault(finding["mode"], []).append(finding)

    upis = [f["value"] for f in findings if f["mode"] == "upi"]
    gateways = [f for f in findings if f["mode"] == "payment_gateway"]
    frames = [f["value"] for f in findings if f["mode"] == "embedded_frame"]
    beneficiary = [f["value"] for f in findings if f["mode"] == "beneficiary_name"]
    personal = [f for f in findings if f["mode"] == "personal_account"]
    crypto = [f for f in findings if f["mode"] == "crypto"]
    gift = [f for f in findings if f["mode"] == "gift_card"]
    links = [f for f in findings if f["mode"] == "payment_link"]
    qr = [f for f in findings if f["mode"] == "upi_qr"]

    modes = {f["mode"] for f in findings}
    base = registrable_domain(domain)
    label = base.split(".")[0]
    results: Dict[str, Dict] = {}

    # A destination is anywhere money is asked to go.
    destinations = bool(upis or crypto or gateways or frames or gift or links or qr
                        or ({"bank_transfer", "card", "net_banking", "wallet", "international"} & modes))
    traceable_modes = {"upi", "card", "bank_transfer", "net_banking", "wallet", "international"}
    regulated_claims = [c for c in (business_claims or [])
                        if c.lower() in ("rbi", "reserve bank", "sebi", "regulated", "gst")]

    def flag(key: str, applicable: bool, triggered: bool, reason: str) -> None:
        results[key] = {
            "applicable": bool(applicable),
            "triggered": bool(triggered) if applicable else False,
            "reason": reason if applicable else "Not applicable on the evidence available.",
            "weight": float(weights.get(key, 0)),
        }

    # 1. Anonymous fund transfer: money requested to a destination whose owner is
    #    not named anywhere on the page.
    flag("p01_anonymous_transfer", destinations, bool(upis or crypto) and not beneficiary,
         "Payment is requested to an identifier with no beneficiary name shown on the page."
         if not beneficiary else "Beneficiary details are shown alongside the payment request.")

    # 2. Personal / individual account while presenting as a business.
    flag("p02_personal_account", destinations, bool(personal) or (bool(beneficiary) and bool(upis)),
         "Payment goes to an individual's account while the page presents itself as a company."
         if (personal or (beneficiary and upis)) else "No individual account is presented as the payee.")

    # 3. Beneficiary unrelated to the claimed brand.
    mismatch = bool(beneficiary) and not any(token and token in beneficiary[0].lower().replace(" ", "")
                                             for token in [label])
    flag("p03_third_party_beneficiary", bool(beneficiary) or bool(upis), mismatch,
         f"Beneficiary '{beneficiary[0]}' does not match the brand the site claims to be ({label})."
         if mismatch else "Beneficiary, where shown, is consistent with the site identity.")

    # 4. UPI identifier inconsistent with the claimed business.
    upi_mismatch = [u for u in upis if label not in u.split("@")[0].replace(".", "").replace("-", "")]
    flag("p04_upi_entity_mismatch", bool(upis), bool(upi_mismatch),
         "UPI ID(s) do not carry the business name the site claims: " + ", ".join(upi_mismatch[:4])
         if upi_mismatch else "UPI identifiers are consistent with the claimed business name.")

    # 5. Multiple unrelated UPI identifiers.
    flag("p05_multiple_upi_identifiers", len(set(upis)) > 0, len(set(upis)) > 1,
         f"{len(set(upis))} different UPI IDs are offered on the same site."
         if len(set(upis)) > 1 else "A single UPI identifier is used.")

    # 6. Payment links pointing to unknown hosts.
    suspicious_links = []
    for link in links:
        host = registrable_domain(re.sub(r"(?i)^https?://", "", link["value"]).split("/")[0])
        if host and host not in KNOWN_PAYMENT_HOSTS:
            suspicious_links.append(host)
    flag("p06_payment_link_unknown_domain", bool(links), bool(suspicious_links),
         "Payment link points to an unrecognised host: " + ", ".join(sorted(set(suspicious_links))[:3])
         if suspicious_links else "No payment link to an unrecognised host was found.")

    # 7. Payment frame on a host that is neither the site nor a recognised gateway.
    unknown_frames = [h for h in frames if registrable_domain(h) not in KNOWN_PAYMENT_HOSTS
                      and registrable_domain(h) != base]
    flag("p07_unidentified_gateway", bool(frames) or bool(gateways), bool(unknown_frames),
         "Payment frame loaded from an unrecognised host: " + ", ".join(sorted(set(unknown_frames))[:3])
         if unknown_frames else "No unrecognised payment frame was found.")

    # 8. Gateway that is unauthorised or blacklisted.
    blacklisted_gateway = bool(intel and intel.get("status") == "blacklist" and gateways)
    flag("p08_unauthorised_gateway", bool(gateways), blacklisted_gateway,
         "The gateway used appears on the Wing's blacklist." if blacklisted_gateway
         else "No evidence that the gateway is unauthorised. Requires verification with the aggregator.")

    # 9. Gateway on an unrecognised domain.
    gateway_mismatch = any(registrable_domain(g.get("detail", "")) not in KNOWN_PAYMENT_HOSTS
                           for g in gateways if g.get("detail"))
    flag("p09_gateway_domain_mismatch", bool(gateways), gateway_mismatch,
         "The gateway named on the page sits on a different, unrecognised domain."
         if gateway_mismatch else "Gateway, where present, is a recognised aggregator.")

    # 10. Payment collection hosted away from the domain that made the offer.
    other_domain_page = any(registrable_domain(h) != base for h in frames) or bool(suspicious_links)
    flag("p10_payment_page_other_domain", destinations, other_domain_page,
         "Payment collection is hosted away from the domain that made the offer."
         if other_domain_page else "Payment collection stays on the same domain.")

    # 11. Crypto-only or hard-to-trace payment.
    crypto_only = bool(crypto) and not (traceable_modes & modes)
    flag("p11_crypto_only", bool(crypto) or destinations, crypto_only,
         "Cryptocurrency is the only payment route offered, or is offered alongside gift cards only."
         if crypto_only else "Crypto is offered alongside traceable payment routes, or not at all.")

    # 12. Gift cards or vouchers demanded as payment.
    flag("p12_gift_card_payment", destinations or bool(gift), bool(gift),
         "Gift card or voucher codes are accepted as payment, which is untraceable and never used by regulated merchants."
         if gift else "No gift-card payment request was found.")

    # 13. QR code without beneficiary information.
    flag("p13_qr_without_beneficiary", bool(qr), bool(qr) and not beneficiary,
         "A QR code is shown for payment with no beneficiary name or UPI handle displayed."
         if qr and not beneficiary else "No unlabelled QR payment request was found.")

    # 14. Payment mode inconsistent with the claimed nature of business.
    inconsistent = bool(regulated_claims) and (bool(personal) or bool(gift) or bool(crypto) or bool(upis))
    flag("p14_mode_inconsistent_with_business", bool(regulated_claims), inconsistent,
         "The site claims a regulated financial identity but collects money by personal UPI, crypto or gift card."
         if inconsistent else "Payment routes are not obviously inconsistent with the claimed business.")

    # 15. Payment identifiers that changed since the previous capture.
    previous = {h.get("value") for h in history if h.get("mode") == "upi"}
    changed = bool(previous) and bool(set(upis)) and not (set(upis) & previous)
    flag("p15_payment_identifier_changed", bool(previous), changed,
         "The UPI identifier on this capture differs from the one recorded previously for this domain: "
         + ", ".join(sorted(set(upis))[:3]) if changed
         else "Payment identifiers are unchanged since the previous capture.")

    applicable_keys = [key for key in FLAG_ORDER if results[key]["applicable"]]
    total_weight = sum(float(weights.get(key, 0)) for key in applicable_keys) or 1.0
    earned = sum(results[key]["weight"] for key in applicable_keys if results[key]["triggered"])
    percentage = round(100.0 * earned / total_weight, 1)
    triggered = [key for key in FLAG_ORDER if results[key]["triggered"]]

    return {
        "flags": results,
        "flag_order": FLAG_ORDER,
        "triggered": triggered,
        "count": len(triggered),
        "applicable": len(applicable_keys),
        "payment_risk_pct": percentage,
        "modes": sorted(modes),
    }

"""Website risk profiling, classification and the recommended action.

Every red flag is a named rule with a weight from scoring.yaml and a written
reason. The overall percentage is the weighted average of the four groups in the
problem statement: domain and infrastructure, website content, payment, and
intelligence correlation. A flag that cannot be evaluated (no TLS handshake was
possible, no registration data was returned) is excluded from its group's
denominator instead of being silently counted as clean.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from .config import CONFIG

AUTHORITY_TOKENS = ("rbi", "reserve bank", "government", "govt", "sebi", "income tax", "gst", "regulated", "certified")
OFFER_TOKENS = ("guaranteed", "assured returns", "pre-approved", "no cibil", "70 percent", "percent off", "% off",
                "percent daily", "double your", "clearance")
URGENCY_TOKENS = ("within 24 hours", "today only", "limited offer", "last chance", "immediately", "act now",
                  "temporarily frozen", "limited to first")

TYPE_RULES: Dict[str, List[str]] = {
    "phishing": ["kyc", "verify", "verification", "login", "password", "cvv", "otp", "card number", "frozen"],
    "fake_investment": ["trading", "daily returns", "profit", "investment", "portfolio", "withdrawal"],
    "fake_loan": ["loan", "pre-approved", "processing fee", "disbursal", "emi", "credit score"],
    "fake_job": ["work from home", "registration fee", "id card", "joining", "salary", "hiring"],
    "fake_ecommerce": ["offer", "discount", "seller", "delivery", "order", "gstin"],
    "fake_customer_care": ["customer care", "helpline", "support", "call us", "toll free"],
    "fake_utility": ["electricity", "bill", "disconnection", "power connection", "board"],
    "crypto_scam": ["usdt", "crypto", "wallet address", "trc20", "bitcoin"],
}

TYPE_LABELS = {
    "phishing": "Phishing website",
    "fake_investment": "Fake investment / trading website",
    "fake_loan": "Fake loan website",
    "fake_job": "Fake job / recruitment website",
    "fake_ecommerce": "Fake e-commerce website",
    "fake_customer_care": "Fake customer-care website",
    "fake_utility": "Fake utility / government payment website",
    "crypto_scam": "Cryptocurrency scam website",
    "benign": "Benign / legitimate website",
    "undetermined": "Suspicious website - category undetermined",
}

_LABELS = {
    "w01_newly_registered": "Recently registered domain",
    "w02_registration_hidden": "Registration details unavailable",
    "w03_lookalike_domain": "Look-alike / typo-squat domain",
    "w04_tld_variation": "TLD variation of a known domain",
    "w05_tls_problem": "Certificate problem",
    "w06_unreachable_or_parked": "Unreachable or parked",
    "w07_authority_claim": "Unsupported authority claim",
    "w08_unrealistic_offer": "Unrealistic offer",
    "w09_urgency_pressure": "Urgency pressure",
    "w10_credential_collection": "Credential collection",
    "w11_brand_domain_mismatch": "Brand / domain mismatch",
    "w12_suspicious_redirect": "Suspicious redirect chain",
    "w13_matches_known_fraud": "Matches known fraudulent content",
    "w14_blacklist_match": "Blacklist match",
    "w15_previously_reported": "Previously reported",
    "w16_previously_actioned": "Previously actioned",
    "w17_shared_payment_identifier": "Shared payment identifier",
    "w18_similar_to_known_fraud": "Similar to known fraud infrastructure",
}


def _age_days(date_string: str) -> Optional[int]:
    if not date_string:
        return None
    text = str(date_string).strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return max(0, (datetime.now(timezone.utc) - parsed).days)
    except ValueError:
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                parsed = datetime.strptime(text[:19], fmt).replace(tzinfo=timezone.utc)
                return max(0, (datetime.now(timezone.utc) - parsed).days)
            except ValueError:
                continue
    return None


def _weights() -> Dict[str, float]:
    return CONFIG.get("website_flags", {}) or {}


def classify(page_text: str, complaint_category: str, signals: Dict,
             complaint_text: str = "") -> Tuple[str, float, Dict]:
    """Rule-based website-type classification with a confidence figure.

    The complaint narrative counts: the problem statement lists it as one of the
    inputs to classification, and for a domain that is no longer online it is the
    only content there is.
    """
    haystack = " ".join([
        (page_text or "").lower(),
        (complaint_category or "").lower(),
        (complaint_text or "")[:4000].lower(),
        " ".join(signals.get("claim_language", []) or []),
        " ".join(signals.get("payment_language", []) or []),
    ])
    scores: Dict[str, int] = {}
    for website_type, tokens in TYPE_RULES.items():
        scores[website_type] = sum(1 for token in tokens if token in haystack)
    best = max(scores.items(), key=lambda item: item[1])
    total = sum(scores.values()) or 1
    if best[1] == 0:
        return "undetermined", 0.35, scores
    confidence = round(min(0.95, 0.4 + 0.55 * (best[1] / total)), 2)
    return best[0], confidence, scores


def assess(domain: str, enrichment: Dict, payment: Dict, signals: Dict,
           intel: Optional[Dict], correlation: Dict, complaint_category: str,
           indicators: List[Dict], complaint_text: str = "") -> Dict:
    weights = _weights()
    flags: Dict[str, Dict] = {}

    def flag(key: str, triggered: Optional[bool], reason: str) -> None:
        flags[key] = {
            "triggered": bool(triggered) if triggered is not None else None,
            "evaluated": triggered is not None,
            "reason": reason,
            "weight": float(weights.get(key, 0)),
        }

    text = (enrichment.get("visible_text") or "")
    lowered = text.lower()
    created_age = _age_days(enrichment.get("rdap_created", ""))
    status = (intel or {}).get("status")
    similar = correlation.get("similar_domains", []) or []
    shared = correlation.get("shared_indicators", {}) or {}
    final_url = enrichment.get("final_url") or ""
    redirects = enrichment.get("redirect_chain") or []
    if isinstance(redirects, str):
        try:
            import json
            redirects = json.loads(redirects)
        except Exception:
            redirects = []

    # A domain the Wing has already verified as genuine is not put through fraud
    # scoring. It stays benign until a reviewer removes it from the list.
    if status == "whitelist":
        return {
            "domain": domain,
            "flags": {},
            "triggered": [],
            "count": 0,
            "applicable": 0,
            "group_scores": {"domain": None, "content": None, "payment": None, "intelligence": None},
            "risk_pct": 0.0,
            "risk_level": "Low",
            "website_type": "benign",
            "website_type_label": TYPE_LABELS["benign"],
            "ai_confidence": 1.0,
            "type_scores": {},
            "action_recommended": "No action (whitelisted)",
            "floors_applied": [],
            "reasons": [{
                "flag": "whitelist", "label": "Whitelisted domain", "weight": 0, "triggered": False,
                "reason": "Domain is on the Wing's verified list: "
                          + ((intel or {}).get("reason") or "no reason recorded")
                          + ". No fraud scoring was applied. A reviewer can remove it from the list.",
            }],
        }

    # ---------------- Domain and infrastructure ----------------
    flag("w01_newly_registered",
         (created_age is not None and created_age <= 180),
         f"Domain registered {created_age} days ago." if created_age is not None
         else "Registration date unavailable, so this flag was not scored.")

    no_rdap = not enrichment.get("rdap_registrar") and not enrichment.get("rdap_created")
    flag("w02_registration_hidden",
         True if (no_rdap and not enrichment.get("failure_reason")) else False,
         "No public registration record was returned for the domain." if no_rdap
         else f"Registrar on record: {enrichment.get('rdap_registrar')}.")

    lookalike = [s for s in similar if s.get("technique") in
                 ("typo_squat", "brand_in_label", "prefix_variant", "homoglyph",
                  "transposition", "omission", "duplication", "affix")]
    flag("w03_lookalike_domain", bool(lookalike),
         "Domain resembles a known domain: " + ", ".join(f"{s['domain']} ({s['technique']})" for s in lookalike[:3])
         if lookalike else "No resemblance to a domain already in the intelligence register.")

    tld_variant = [s for s in similar if s.get("technique") == "tld_swap"]
    flag("w04_tld_variation", bool(tld_variant),
         "Same name registered under a different suffix: " + ", ".join(s["domain"] for s in tld_variant[:3])
         if tld_variant else "No TLD variation of a known domain was found.")

    tls_problem: Optional[bool] = None
    tls_reason = "TLS certificate could not be examined for this domain."
    if enrichment.get("tls_issuer"):
        tls_problem = False
        tls_reason = f"Certificate issued by {enrichment.get('tls_issuer')}, valid until {enrichment.get('tls_not_after')}."
    elif str(final_url).startswith("https://"):
        tls_problem = True
        tls_reason = "Site is served over HTTPS but the certificate could not be validated."
    flag("w05_tls_problem", tls_problem, tls_reason)

    flag("w06_unreachable_or_parked",
         bool(enrichment.get("failure_reason")) and enrichment.get("http_status") in (None, 0),
         f"Capture failed: {enrichment.get('failure_reason')}." if enrichment.get("failure_reason")
         else "Site responded to the capture request.")

    # ---------------- Website content ----------------
    authority = [t for t in AUTHORITY_TOKENS if t in lowered]
    flag("w07_authority_claim", bool(authority),
         "Page claims an authority it cannot evidence: " + ", ".join(authority[:5])
         if authority else "No government or regulator identity is claimed.")

    offer = [t for t in OFFER_TOKENS if t in lowered]
    flag("w08_unrealistic_offer", bool(offer),
         "Unrealistic offer language: " + ", ".join(offer[:5]) if offer
         else "No unrealistic return or discount language was found.")

    urgency = [t for t in URGENCY_TOKENS if t in lowered]
    flag("w09_urgency_pressure", bool(urgency),
         "Pressure to act immediately: " + ", ".join(urgency[:5]) if urgency
         else "No urgency pressure was found.")

    credentials = bool(signals.get("has_password_field") or signals.get("has_card_field") or signals.get("has_otp_field"))
    collected = ", ".join(filter(None, [
        "a password" if signals.get("has_password_field") else "",
        "card details" if signals.get("has_card_field") else "",
        "an OTP" if signals.get("has_otp_field") else "",
    ]))
    flag("w10_credential_collection", credentials,
         ("Page collects " + collected + ".") if credentials else "No credential fields were found on the page.")

    brand_mismatch = bool(lookalike) and bool(authority or credentials)
    flag("w11_brand_domain_mismatch", brand_mismatch,
         "Page presents a brand identity while sitting on a domain that resembles, but is not, that brand's domain."
         if brand_mismatch else "Brand presentation and domain are consistent, or no brand claim was made.")

    flag("w12_suspicious_redirect", len(redirects) >= 2,
         f"Request passed through {len(redirects)} URLs before settling on {final_url}."
         if len(redirects) >= 2 else "Direct response with no redirect chain of note.")

    known_bad = any(s.get("status") in ("blacklist", "actioned") for s in similar)
    flag("w13_matches_known_fraud", known_bad,
         "Content and naming match a domain already blacklisted or actioned." if known_bad
         else "No match against previously actioned infrastructure.")

    # ---------------- Intelligence correlation ----------------
    flag("w14_blacklist_match", status == "blacklist",
         f"Blacklisted: {(intel or {}).get('reason', '')} (source: {(intel or {}).get('source', 'n/a')})."
         if status == "blacklist" else "Domain is not on a blacklist available to this workstation.")

    prior = len(correlation.get("complaint_ids", []) or [])
    flag("w15_previously_reported", prior > 0,
         f"Appears in {prior} complaint(s) already on record: " + ", ".join(correlation.get("complaint_ids", [])[:4])
         if prior else "First appearance in the complaint register.")

    flag("w16_previously_actioned", status == "actioned",
         "A blocking or takedown action was already taken on this domain." if status == "actioned"
         else "No previous action on record.")

    shared_payment = {k: v for k, v in shared.items() if k in ("upi", "crypto", "payment_link")}
    flag("w17_shared_payment_identifier", bool(shared_payment),
         "Payment identifiers are shared with other complaints: "
         + "; ".join(f"{k}: {', '.join(v[:3])}" for k, v in shared_payment.items())
         if shared_payment else "No payment identifier is shared with another complaint on record.")

    flag("w18_similar_to_known_fraud", bool(similar),
         "Related to known infrastructure: " + ", ".join(f"{s['domain']} ({s['technique']})" for s in similar[:3])
         if similar else "No related infrastructure found.")

    # ---------------- Group scoring ----------------
    group_of = {
        "domain": ["w01_newly_registered", "w02_registration_hidden", "w03_lookalike_domain",
                   "w04_tld_variation", "w05_tls_problem", "w06_unreachable_or_parked"],
        "content": ["w07_authority_claim", "w08_unrealistic_offer", "w09_urgency_pressure",
                    "w10_credential_collection", "w11_brand_domain_mismatch",
                    "w12_suspicious_redirect", "w13_matches_known_fraud"],
        "intelligence": ["w14_blacklist_match", "w15_previously_reported", "w16_previously_actioned",
                         "w17_shared_payment_identifier", "w18_similar_to_known_fraud"],
    }
    capture_failed = bool(enrichment.get("failure_reason")) and not enrichment.get("final_url")
    group_scores: Dict[str, Optional[float]] = {}
    for group, keys in group_of.items():
        if group == "content" and capture_failed:
            # Nothing was rendered, so content rules have nothing to look at.
            # Scoring them as "clean" would drag every dead domain downwards.
            group_scores[group] = None
            continue
        available = sum(flags[k]["weight"] for k in keys if flags[k]["evaluated"])
        earned = sum(flags[k]["weight"] for k in keys if flags[k]["evaluated"] and flags[k]["triggered"])
        group_scores[group] = round(100.0 * earned / available, 1) if available else None
    group_scores["payment"] = payment.get("payment_risk_pct")

    group_weights = CONFIG["risk"]["groups"]
    numerator = 0.0
    denominator = 0.0
    for group, weight in group_weights.items():
        score = group_scores.get(group)
        if score is None:
            continue
        numerator += float(weight) * score
        denominator += float(weight)
    overall = round(numerator / denominator, 1) if denominator else 0.0

    # Decisive single signals raise the score to a floor. A weighted average
    # alone would let a blacklisted domain read as "low" because the page was
    # offline at capture time; the floors are configurable in scoring.yaml.
    floors = CONFIG["risk"].get("floors", {}) or {}
    applied_floors: List[Dict] = []

    def apply_floor(key: str, condition: bool, reason: str) -> None:
        if condition and float(floors.get(key, 0)) > 0:
            applied_floors.append({"key": key, "value": float(floors[key]), "reason": reason})

    shared_payment_keys = [k for k in (shared or {}) if k in ("upi", "crypto", "payment_link")]
    apply_floor("blacklist", status == "blacklist",
                "Blacklist match sets the minimum risk level to High.")
    apply_floor("actioned", status == "actioned",
                "A previous blocking action sets the minimum risk level to Medium.")
    apply_floor("phishing_pattern", bool(lookalike) and bool(signals.get("has_card_field") or signals.get("has_password_field") or signals.get("has_otp_field")),
                "A look-alike domain that collects credentials sets the minimum risk level to High.")
    apply_floor("shared_payment_identifier", bool(shared_payment_keys),
                "A payment identifier shared with other complaints sets the minimum risk level to Medium.")
    apply_floor("repeated_complaints", len(correlation.get("complaint_ids", []) or []) >= 2,
                "Two or more complaints against the same domain set the minimum risk level to Medium.")
    apply_floor("complaint_with_payment_identifier",
                bool(correlation.get("complaint_ids")) and bool([i for i in indicators if i.get("kind") in ("upi", "crypto", "payment_link")]),
                "A complaint that names a payment identifier sets the minimum risk level to Medium.")

    if applied_floors:
        overall = round(max(overall, max(item["value"] for item in applied_floors)), 1)

    levels = CONFIG["risk"]["levels"]
    if overall >= float(levels.get("critical", 90)):
        level = "Critical"
    elif overall >= float(levels["high"]):
        level = "High"
    elif overall >= float(levels["medium"]):
        level = "Medium"
    else:
        level = "Low"

    website_type, confidence, type_scores = classify(
        text.split("[page:")[0], complaint_category, signals, complaint_text)

    triggered = [key for key, value in flags.items() if value["triggered"]]
    if status in ("blacklist", "actioned") or (overall >= float(levels["high"]) and website_type != "benign"):
        action = "Block and issue notice"
    elif overall >= float(levels["medium"]):
        action = "Verify"
    else:
        action = "Monitor"

    reasons = [
        {"flag": key, "label": _LABELS.get(key, key), "reason": value["reason"],
         "weight": value["weight"], "triggered": value["triggered"]}
        for key, value in flags.items() if value["evaluated"]
    ]
    for item in applied_floors:
        reasons.append({"flag": "floor_" + item["key"], "label": "Minimum score applied",
                        "reason": item["reason"], "weight": item["value"], "triggered": True})

    return {
        "domain": domain,
        "flags": flags,
        "triggered": triggered,
        "count": len(triggered),
        "applicable": len([v for v in flags.values() if v["evaluated"]]) + int(payment.get("applicable", 0) or 0),
        "group_scores": group_scores,
        "risk_pct": overall,
        "risk_level": level,
        "website_type": website_type,
        "website_type_label": TYPE_LABELS.get(website_type, website_type),
        "ai_confidence": confidence,
        "type_scores": type_scores,
        "action_recommended": action,
        "reasons": reasons,
        "floors_applied": applied_floors,
    }

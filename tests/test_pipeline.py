"""Unit tests for the deterministic parts of PatrolLens.

These tests do not touch the network. They cover the pieces a reviewer can check
by reading: extraction with offsets, look-alike generation, complaint intake,
payment red flags, risk scoring and the human gate on notice drafting.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import payments, risk  # noqa: E402
from backend.extract import extract_indicators, label_similarity, lookalikes, registrable_domain  # noqa: E402
from backend.ingest import map_headers  # noqa: E402


SAMPLE = (
    "Complainant received a WhatsApp message from +91 98765 43210 asking her to open "
    "http://kavipay-secure-login.in/verify and pay Rs 499 to kavipay.help@okhdfcbank. "
    "She was told to send the screenshot to telegram @kavipay_support. "
    "The Instagram profile instagram.com/kavipay.official advertised the same offer."
)


class ExtractionTests(unittest.TestCase):
    def test_kinds_and_offsets(self):
        found = {item["kind"]: item for item in extract_indicators(SAMPLE)}
        for kind in ("url", "domain", "upi", "telegram", "instagram", "phone"):
            self.assertIn(kind, found, f"{kind} was not extracted")
        domain = found["domain"]
        self.assertEqual(domain["normalized"], "kavipay-secure-login.in")
        self.assertEqual(SAMPLE[domain["char_start"]:domain["char_end"]],
                         "http://kavipay-secure-login.in/verify")

    def test_platform_hosts_are_not_suspect_domains(self):
        domains = {item["normalized"] for item in extract_indicators(SAMPLE) if item["kind"] == "domain"}
        self.assertNotIn("instagram.com", domains)

    def test_phone_is_normalised_once(self):
        phones = [item["normalized"] for item in extract_indicators(SAMPLE) if item["kind"] == "phone"]
        self.assertEqual(phones.count("+919876543210"), 1)

    def test_email_is_not_mistaken_for_upi(self):
        items = extract_indicators("write to help@kavipay-support.co.in")
        kinds = {item["kind"] for item in items}
        self.assertIn("email", kinds)
        self.assertNotIn("upi", kinds)


class LookAlikeTests(unittest.TestCase):
    def test_brand_inside_label(self):
        similar, technique, _ = label_similarity("kavipay-secure-login.in", "kavipay.in")
        self.assertTrue(similar)
        self.assertEqual(technique, "brand_in_label")

    def test_tld_swap(self):
        hits = lookalikes("kavipay.com", ["kavipay.in"])
        self.assertIn(("kavipay.in", "tld_swap"), hits)

    def test_unrelated_domain_is_not_similar(self):
        similar, _, _ = label_similarity("chennaimart.in", "kavipay.in")
        self.assertFalse(similar)

    def test_registrable_domain_for_indian_cctld(self):
        self.assertEqual(registrable_domain("a.b.kavipay.co.in"), "kavipay.co.in")


class IngestTests(unittest.TestCase):
    def test_header_aliases(self):
        headers = ["Complaint ID", "Date of Complaint", "Crime Additional Information",
                   "Suspect Mobile", "District"]
        mapping = map_headers(headers)
        self.assertEqual(mapping["complaint_id"], 0)
        self.assertEqual(mapping["additional_info"], 2)
        self.assertEqual(mapping["suspect_phone"], 3)


class PaymentTests(unittest.TestCase):
    def test_personal_upi_and_gift_card_fire(self):
        page = ("Pay the processing fee of Rs 1,999 to 9876543210@ybl. Beneficiary: A. Murugan. "
                "Or send an Amazon gift card code. Crypto accepted in USDT.")
        findings = payments.detect_payment_modes(page, {}, [], "quickcash-loan-apply.in")
        result = payments.evaluate_payment_flags(findings, page, "quickcash-loan-apply.in", None, [], [])
        self.assertTrue(result["flags"]["p02_personal_account"]["triggered"])
        self.assertTrue(result["flags"]["p12_gift_card_payment"]["triggered"])
        # Crypto is offered next to UPI and gift cards, so it is not crypto-only.
        self.assertFalse(result["flags"]["p11_crypto_only"]["triggered"])
        self.assertGreater(result["payment_risk_pct"], 40)

    def test_crypto_only_page_fires(self):
        page = "Send USDT (TRC20) to TQ5dN3sK8xLpR2vYbW7cM4hJ6fG9aE1zXk. No KYC required."
        findings = payments.detect_payment_modes(page, {}, [], "example-scam.in")
        result = payments.evaluate_payment_flags(findings, page, "example-scam.in", None, [], [])
        self.assertTrue(result["flags"]["p11_crypto_only"]["triggered"])

    def test_clean_page_scores_low(self):
        page = "ChennaiMart official store. Card payment through Razorpay. Standard terms apply."
        findings = payments.detect_payment_modes(page, {}, [], "chennaimart.in")
        result = payments.evaluate_payment_flags(findings, page, "chennaimart.in", None, [], [])
        self.assertLess(result["payment_risk_pct"], 30)


class RiskTests(unittest.TestCase):
    def _assess(self, enrichment, payment_pct=0.0, intel=None, correlation=None, signals=None):
        payment = {"payment_risk_pct": payment_pct, "applicable": 15}
        return risk.assess(
            "kavipay-secure-login.in", enrichment, payment, signals or {},
            intel, correlation or {"complaint_ids": [], "similar_domains": [], "shared_indicators": {}},
            "Online Financial Fraud", [], "",
        )

    def test_blacklist_floor_raises_level(self):
        result = self._assess({"visible_text": "", "final_url": "", "failure_reason": "dns_resolution_failure"},
                              intel={"status": "blacklist", "reason": "demo", "source": "csv"})
        self.assertGreaterEqual(result["risk_pct"], 85)
        self.assertIn(result["risk_level"], ("High", "Critical"))

    def test_whitelist_is_benign_and_unscored(self):
        result = self._assess({}, intel={"status": "whitelist", "reason": "verified"})
        self.assertEqual(result["risk_pct"], 0.0)
        self.assertEqual(result["website_type"], "benign")
        self.assertEqual(result["action_recommended"], "No action (whitelisted)")

    def test_content_group_excluded_when_capture_failed(self):
        result = self._assess({"visible_text": "", "final_url": "", "failure_reason": "dns_resolution_failure"})
        self.assertIsNone(result["group_scores"]["content"])

    def test_phishing_pattern_floor(self):
        enrichment = {
            "visible_text": "KaviPay KYC verification. RBI regulated. Enter debit card number and CVV.",
            "final_url": "http://kavipay-secure-login.in/verify",
            "redirect_chain": ["http://kavipay-secure-login.in/verify"],
        }
        signals = {"has_card_field": True, "claim_language": ["rbi"]}
        correlation = {"complaint_ids": ["C1"], "similar_domains": [
            {"domain": "kavipay.in", "technique": "brand_in_label", "status": "whitelist"}],
            "shared_indicators": {}}
        result = self._assess(enrichment, payment_pct=40, correlation=correlation, signals=signals)
        self.assertGreaterEqual(result["risk_pct"], 75)
        self.assertIn(result["risk_level"], ("High", "Critical"))


class AuthTests(unittest.TestCase):
    def test_password_hash_roundtrip(self):
        from backend import auth

        stored = auth.hash_password("correct horse battery")
        self.assertTrue(auth.verify_password("correct horse battery", stored))
        self.assertFalse(auth.verify_password("wrong password", stored))
        self.assertNotIn("correct horse", stored)

    def test_role_matrix(self):
        from backend import auth

        # The officer does the case work and cannot manage accounts.
        self.assertTrue(auth.permitted("investigating_officer", "assess"))
        self.assertTrue(auth.permitted("investigating_officer", "notice"))
        self.assertFalse(auth.permitted("investigating_officer", "users"))
        # The administrator manages accounts and cannot do the case work.
        self.assertTrue(auth.permitted("administrator", "users"))
        self.assertTrue(auth.permitted("administrator", "audit"))
        self.assertFalse(auth.permitted("administrator", "assess"))
        self.assertFalse(auth.permitted("administrator", "notice"))

    def test_action_mapping(self):
        from backend.api import action_for

        self.assertEqual(action_for("/api/users", "GET"), "users")
        self.assertEqual(action_for("/api/domains/example.in/assess", "POST"), "assess")
        self.assertEqual(action_for("/api/domains/example.in/notice", "POST"), "notice")
        self.assertEqual(action_for("/api/ingest", "POST"), "ingest")
        self.assertEqual(action_for("/api/queue", "GET"), "read")


class InfrastructureTests(unittest.TestCase):
    def test_reference_domains(self):
        from backend import infrastructure

        self.assertEqual(infrastructure.REFERENCE_DOMAINS, ["example.com", "example.net", "example.org"])

    def test_private_addresses_are_not_clustered(self):
        from backend import infrastructure

        self.assertFalse(infrastructure._is_public("127.0.0.1"))
        self.assertFalse(infrastructure._is_public("192.168.1.10"))
        self.assertTrue(infrastructure._is_public("192.0.43.8"))


class NoticeGateTests(unittest.TestCase):
    def test_notice_refused_without_assessment(self):
        from backend import notices

        with self.assertRaises(ValueError):
            notices.build_notice("example.invalid", actor="test")


if __name__ == "__main__":
    unittest.main()

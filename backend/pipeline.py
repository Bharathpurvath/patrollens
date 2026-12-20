"""The pipeline: intake, extraction, correlation, capture, scoring.

`process_file` is what runs when an officer drops the daily export in.
`assess_domain` is what runs per website, and it is deliberately re-runnable:
each run stores a new enrichment record and a new assessment, so the history of
what a site looked like on each date is preserved.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from . import correlate, enrich, infrastructure, payments, risk
from .db import audit, connect, init_db, load_json, now, rows_to_dicts
from .extract import extract_indicators, registrable_domain
from .ingest import parse_upload


def upsert_complaint(conn, record: Dict, source_file: str) -> None:
    conn.execute(
        """INSERT INTO complaints (complaint_id, received_date, category, district, station,
                                   additional_info, suspect_name, suspect_phone, suspect_account,
                                   source_file, source_row, ingested_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(complaint_id) DO UPDATE SET
             received_date=excluded.received_date, category=excluded.category,
             district=excluded.district, station=excluded.station,
             additional_info=excluded.additional_info, suspect_name=excluded.suspect_name,
             suspect_phone=excluded.suspect_phone, suspect_account=excluded.suspect_account,
             source_file=excluded.source_file, source_row=excluded.source_row""",
        (record.get("complaint_id"), record.get("received_date"), record.get("category"),
         record.get("district"), record.get("station"), record.get("additional_info"),
         record.get("suspect_name"), record.get("suspect_phone"), record.get("suspect_account"),
         source_file, int(record.get("_row") or 0), now()),
    )


def store_indicators(conn, complaint_id: str, indicators: List[Dict]) -> int:
    stored = 0
    for indicator in indicators:
        try:
            conn.execute(
                """INSERT OR IGNORE INTO indicators
                   (complaint_id, kind, value, normalized, char_start, char_end, snippet,
                    confidence, extractor, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (complaint_id, indicator["kind"], indicator["value"], indicator["normalized"],
                 indicator.get("char_start"), indicator.get("char_end"), indicator.get("snippet"),
                 indicator.get("confidence", 0.9), indicator.get("extractor", "rules"), now()),
            )
            stored += 1
        except Exception:
            continue
    return stored


def structured_indicators(record: Dict) -> List[Dict]:
    """Turn the suspect columns into indicators in their own right."""
    out: List[Dict] = []
    phone = (record.get("suspect_phone") or "").strip()
    if phone:
        digits = "".join(ch for ch in phone if ch.isdigit())
        if len(digits) >= 10:
            out.append({"kind": "phone", "value": phone, "normalized": "+91" + digits[-10:],
                        "char_start": None, "char_end": None,
                        "snippet": "Suspect mobile field", "confidence": 1.0,
                        "extractor": "structured_field"})
    account = (record.get("suspect_account") or "").strip()
    if account:
        kind = "upi" if "@" in account and "." not in account.split("@")[-1] else "account_reference"
        out.append({"kind": kind, "value": account, "normalized": account.lower(),
                    "char_start": None, "char_end": None,
                    "snippet": "Suspect account field", "confidence": 1.0,
                    "extractor": "structured_field"})
    return out


def process_file(filename: str, data: bytes, actor: str = "operator") -> Dict:
    """Ingest one complaint export and extract everything in it."""
    init_db()
    records = parse_upload(filename, data)
    conn = connect()
    summary = {"file": filename, "rows_read": len(records), "rows_imported": 0,
               "rows_skipped": [], "indicators": 0, "domains": []}
    try:
        for record in records:
            complaint_id = record.get("complaint_id") or ""
            text = (record.get("additional_info") or "").strip()
            if not text:
                summary["rows_skipped"].append({
                    "row": record.get("_row"), "complaint_id": complaint_id,
                    "reason": "Crime Additional Information is empty - nothing to extract.",
                })
                continue
            upsert_complaint(conn, record, filename)
            indicators = extract_indicators(text) + structured_indicators(record)
            store_indicators(conn, complaint_id, indicators)
            summary["rows_imported"] += 1
            summary["indicators"] += len(indicators)
            for indicator in indicators:
                if indicator["kind"] == "domain":
                    summary["domains"].append(indicator["normalized"])
        summary["domains"] = sorted(set(summary["domains"]))
        audit(conn, actor, "ingest", "file", filename,
              {"rows_read": summary["rows_read"], "rows_imported": summary["rows_imported"],
               "rows_skipped": len(summary["rows_skipped"])})
        conn.commit()
    finally:
        conn.close()
    return summary


def record_enrichment(conn, record: Dict) -> None:
    columns = [
        "domain", "checked_at", "http_status", "final_url", "redirect_chain", "page_title",
        "snapshot_path", "snapshot_sha256", "screenshot_path", "visible_text", "resolved_ips",
        "nameservers", "mx_records", "asn", "org", "tls_issuer", "tls_not_before",
        "tls_not_after", "rdap_registrar", "rdap_created", "rdap_expires", "rdap_status",
        "rdap_abuse_email", "failure_reason", "signals", "pages", "snapshots",
        "tls_fingerprint",
    ]
    values = [record.get(column) for column in columns]
    conn.execute(
        f"INSERT INTO enrichments ({', '.join(columns)}) VALUES ({', '.join(['?'] * len(columns))})",
        values,
    )


def latest_enrichment(conn, domain: str) -> Optional[Dict]:
    row = conn.execute(
        "SELECT * FROM enrichments WHERE domain = ? ORDER BY checked_at DESC, id DESC LIMIT 1",
        (domain,),
    ).fetchone()
    if not row:
        return None
    record = dict(row)
    for key in ("redirect_chain", "resolved_ips", "nameservers", "mx_records",
                "signals", "pages", "snapshots"):
        record[key] = load_json(record.get(key), [] if key != "signals" else {})
    return record


def domain_indicators(conn, domain: str) -> List[Dict]:
    rows = conn.execute(
        "SELECT * FROM indicators WHERE kind = 'domain' AND normalized = ?", (domain,)
    ).fetchall()
    complaint_ids = sorted({row["complaint_id"] for row in rows})
    if not complaint_ids:
        return []
    placeholders = ",".join("?" * len(complaint_ids))
    rows = conn.execute(
        f"SELECT * FROM indicators WHERE complaint_id IN ({placeholders})", complaint_ids
    ).fetchall()
    return rows_to_dicts(rows)


def payment_history(conn, domain: str) -> List[Dict]:
    rows = conn.execute(
        "SELECT * FROM payment_findings WHERE domain = ? ORDER BY checked_at DESC", (domain,)
    ).fetchall()
    return rows_to_dicts(rows)


def store_payment_findings(conn, domain: str, findings: List[Dict]) -> None:
    conn.execute("DELETE FROM payment_findings WHERE domain = ?", (domain,))
    for finding in findings:
        conn.execute(
            """INSERT INTO payment_findings (domain, mode, value, evidence, detail, checked_at)
               VALUES (?,?,?,?,?,?)""",
            (domain, finding["mode"], finding.get("value"), finding.get("evidence"),
             finding.get("detail"), now()),
        )


def assess_domain(domain: str, actor: str = "operator", capture: bool = True) -> Dict:
    """Capture (optionally), score and store the profile for one domain."""
    init_db()
    base = registrable_domain(domain)
    conn = connect()
    try:
        if capture:
            record = enrich.enrich_domain(base)
            record_enrichment(conn, record)
            audit(conn, actor, "capture", "domain", base,
                  {"status": record.get("http_status"), "failure": record.get("failure_reason"),
                   "mode": record.get("capture_mode")})
            conn.commit()

        enrichment = latest_enrichment(conn, base) or {}
        signals = enrichment.get("signals") or {}
        intel = correlate.intel_status(conn, base)
        profile = correlate.domain_profile(conn, base)
        indicators = domain_indicators(conn, base)

        findings = payments.detect_payment_modes(
            enrichment.get("visible_text") or "", signals, indicators, base)
        history = payment_history(conn, base)
        business_claims = signals.get("claim_language", []) or []
        payment = payments.evaluate_payment_flags(
            findings, enrichment.get("visible_text") or "", base, intel, history, business_claims)

        categories = [row.get("category") for row in profile.get("complaints", []) if row.get("category")]
        category = categories[0] if categories else ""

        narrative = " ".join((row.get("additional_info") or "") for row in
                             _complaint_texts(conn, profile.get("complaint_ids", [])))
        assessment = risk.assess(base, enrichment, payment, signals, intel, profile, category,
                                 indicators, narrative)

        store_payment_findings(conn, base, findings)
        conn.execute(
            """INSERT INTO assessments (domain, complaint_ids, website_type, fraud_type, ai_confidence,
                                        payment_risk_pct, red_flag_count, applicable_criteria, risk_pct,
                                        risk_level, flags, reasons, group_scores, action_recommended,
                                        human_status, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (base, json.dumps(profile.get("complaint_ids", [])), assessment["website_type"],
             category, assessment["ai_confidence"], payment["payment_risk_pct"],
             assessment["count"], assessment["applicable"], assessment["risk_pct"],
             assessment["risk_level"], json.dumps(assessment["flags"]),
             json.dumps(assessment["reasons"]), json.dumps(assessment["group_scores"]),
             assessment["action_recommended"],
             "not_required" if str(assessment["action_recommended"]).startswith("No action") else "pending",
             now()),
        )
        assessment_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        audit(conn, actor, "assess", "domain", base,
              {"risk_pct": assessment["risk_pct"], "risk_level": assessment["risk_level"],
               "flags": assessment["count"]})
        conn.commit()
        assessment["assessment_id"] = assessment_id
        assessment["payment"] = payment
        assessment["payment_findings"] = findings
        assessment["enrichment"] = enrichment
        assessment["intel"] = intel
        assessment["correlation"] = profile
        return assessment
    finally:
        conn.close()


def _complaint_texts(conn, complaint_ids: List[str]) -> List[Dict]:
    if not complaint_ids:
        return []
    placeholders = ",".join("?" * len(complaint_ids))
    return rows_to_dicts(conn.execute(
        f"SELECT additional_info FROM complaints WHERE complaint_id IN ({placeholders})",
        complaint_ids).fetchall())


def latest_assessment(conn, domain: str) -> Optional[Dict]:
    row = conn.execute(
        "SELECT * FROM assessments WHERE domain = ? ORDER BY created_at DESC, id DESC LIMIT 1",
        (domain,),
    ).fetchone()
    if not row:
        return None
    record = dict(row)
    record["flags"] = load_json(record.get("flags"), {})
    record["group_scores"] = load_json(record.get("group_scores"), {})
    record["reasons"] = load_json(record.get("reasons"), [])
    record["complaint_ids"] = load_json(record.get("complaint_ids"), [])
    return record


def domain_record(domain: str) -> Dict:
    """Everything the UI needs for one domain, assembled in one place."""
    base = registrable_domain(domain)
    conn = connect()
    try:
        assessment = latest_assessment(conn, base)
        enrichment = latest_enrichment(conn, base)
        profile = correlate.domain_profile(conn, base)
        findings = payment_history(conn, base)
        complaints = []
        for complaint_id in profile.get("complaint_ids", []):
            row = conn.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
            if row:
                complaints.append(dict(row))
        related = []
        seen_related = set()
        for indicator in domain_indicators(conn, base):
            if indicator["kind"] == "domain":
                continue
            for link in conn.execute(
                """SELECT DISTINCT complaint_id FROM indicators
                   WHERE kind = ? AND normalized = ? AND complaint_id != ?""",
                (indicator["kind"], indicator["normalized"], indicator["complaint_id"]),
            ):
                key = (indicator["kind"], indicator["normalized"], link["complaint_id"])
                if key in seen_related:
                    continue
                seen_related.add(key)
                related.append({"kind": indicator["kind"], "value": indicator["normalized"],
                                "complaint_id": link["complaint_id"]})
        notices = rows_to_dicts(conn.execute(
            "SELECT * FROM notices WHERE domain = ? ORDER BY created_at DESC", (base,)
        ).fetchall())
        for notice in notices:
            # The detail view links the drafted documents; the paths are stored and the
            # download route serves them by file name.
            notice["docx_download"] = (
                "/api/download/" + Path(notice["docx_path"]).name if notice.get("docx_path") else ""
            )
            notice["pdf_download"] = (
                "/api/download/" + Path(notice["pdf_path"]).name if notice.get("pdf_path") else ""
            )
        alerts = rows_to_dicts(conn.execute(
            "SELECT * FROM alerts WHERE domain = ? ORDER BY created_at DESC LIMIT 20", (base,)
        ).fetchall())
        history = rows_to_dicts(conn.execute(
            """SELECT id, checked_at, http_status, final_url, snapshot_sha256, failure_reason
               FROM enrichments WHERE domain = ? ORDER BY checked_at DESC LIMIT 20""", (base,)
        ).fetchall())
        return {
            "domain": base,
            "infrastructure": infrastructure.domain_clusters(base),
            "assessment": assessment,
            "enrichment": enrichment,
            "correlation": profile,
            "payment_findings": findings,
            "complaints": complaints,
            "related": related[:50],
            "notices": notices,
            "alerts": alerts,
            "history": history,
        }
    finally:
        conn.close()


def queue() -> List[Dict]:
    """One row per domain: the patrolling queue."""
    conn = connect()
    try:
        rows = conn.execute(
            """SELECT i.normalized AS domain,
                      COUNT(DISTINCT i.complaint_id) AS complaints,
                      (SELECT a.risk_pct FROM assessments a WHERE a.domain = i.normalized
                        ORDER BY a.created_at DESC, a.id DESC LIMIT 1) AS risk_pct,
                      (SELECT a.risk_level FROM assessments a WHERE a.domain = i.normalized
                        ORDER BY a.created_at DESC, a.id DESC LIMIT 1) AS risk_level,
                      (SELECT a.website_type FROM assessments a WHERE a.domain = i.normalized
                        ORDER BY a.created_at DESC, a.id DESC LIMIT 1) AS website_type,
                      (SELECT a.human_status FROM assessments a WHERE a.domain = i.normalized
                        ORDER BY a.created_at DESC, a.id DESC LIMIT 1) AS human_status,
                      (SELECT a.action_recommended FROM assessments a WHERE a.domain = i.normalized
                        ORDER BY a.created_at DESC, a.id DESC LIMIT 1) AS action_recommended,
                      (SELECT d.status FROM intel_domains d WHERE d.domain = i.normalized) AS intel_status
               FROM indicators i WHERE i.kind = 'domain'
               GROUP BY i.normalized ORDER BY risk_pct DESC NULLS LAST, complaints DESC""",
        ).fetchall()
        out = rows_to_dicts(rows)
        for row in out:
            row["website_type"] = risk.TYPE_LABELS.get(row.get("website_type") or "", row.get("website_type"))
        return out
    finally:
        conn.close()


def stats() -> Dict:
    conn = connect()
    try:
        def scalar(query: str, default=0):
            row = conn.execute(query).fetchone()
            return (row[0] if row and row[0] is not None else default)

        return {
            "complaints": scalar("SELECT COUNT(*) FROM complaints"),
            "indicators": scalar("SELECT COUNT(*) FROM indicators"),
            "domains": scalar("SELECT COUNT(DISTINCT normalized) FROM indicators WHERE kind = 'domain'"),
            "captures": scalar("SELECT COUNT(DISTINCT domain) FROM enrichments"),
            "high_risk": scalar("SELECT COUNT(*) FROM assessments WHERE risk_level IN ('High','Critical')"),
            "pending_review": scalar(
                """SELECT COUNT(*) FROM (
                       SELECT domain, human_status FROM assessments a
                       WHERE a.id IN (SELECT MAX(id) FROM assessments GROUP BY domain)
                         AND a.human_status = 'pending')"""),
            "alerts": scalar("SELECT COUNT(*) FROM alerts WHERE acknowledged = 0"),
            "last_ingest": scalar("SELECT MAX(ingested_at) FROM complaints", ""),
        }
    finally:
        conn.close()

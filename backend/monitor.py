"""Periodic monitoring: re-capture a domain and report what changed.

The problem statement asks for monitoring of IP, DNS, hosting, registrar, TLS,
content, payment gateway and payment identifier changes, with alerts when
something moves. This module does that comparison and stores one alert per
detected change. It does not run on a timer inside the app; the officer (or a
scheduled task on the workstation) triggers a run, and the interval is recorded
in scoring.yaml.
"""
from __future__ import annotations

import json
from typing import Dict, List, Optional

from . import pipeline
from .db import audit, connect, load_json, now

WATCHED_STATUSES = ("blacklist", "actioned", "watchlist", "reported")


def _diff(previous: Optional[Dict], current: Dict) -> List[Dict]:
    changes: List[Dict] = []
    if not previous:
        changes.append({"kind": "first_capture", "detail": "First capture recorded for this domain."})
        return changes

    previous_ips = load_json(previous.get("resolved_ips"), []) or []
    current_ips = load_json(current.get("resolved_ips"), []) or []
    if previous_ips != current_ips:
        changes.append({"kind": "ip_change",
                        "detail": f"Resolved IP changed from {previous_ips} to {current_ips}."})

    if previous.get("tls_issuer") and current.get("tls_issuer") and \
            previous.get("tls_issuer") != current.get("tls_issuer"):
        changes.append({"kind": "certificate_change",
                        "detail": f"Certificate issuer changed from {previous.get('tls_issuer')} to {current.get('tls_issuer')}."})

    if previous.get("snapshot_sha256") and current.get("snapshot_sha256") and \
            previous.get("snapshot_sha256") != current.get("snapshot_sha256"):
        changes.append({"kind": "content_change",
                        "detail": "Page content changed since the previous capture (snapshot hash differs)."})

    if (previous.get("http_status") or 0) != (current.get("http_status") or 0):
        changes.append({"kind": "availability_change",
                        "detail": f"HTTP status changed from {previous.get('http_status')} to {current.get('http_status')}."})

    if bool(previous.get("failure_reason")) != bool(current.get("failure_reason")):
        changes.append({"kind": "reachability_change",
                        "detail": f"Reachability changed: previous failure '{previous.get('failure_reason') or 'none'}', "
                                  f"current failure '{current.get('failure_reason') or 'none'}'."})

    if previous.get("rdap_registrar") and current.get("rdap_registrar") and \
            previous.get("rdap_registrar") != current.get("rdap_registrar"):
        changes.append({"kind": "registrar_change",
                        "detail": f"Registrar changed from {previous.get('rdap_registrar')} to {current.get('rdap_registrar')}."})
    return changes


def _payment_changes(previous: List[Dict], current: List[Dict]) -> List[Dict]:
    before = {(row.get("mode"), (row.get("value") or "").lower()) for row in previous}
    after = {(row.get("mode"), (row.get("value") or "").lower()) for row in current}
    changes = []
    added = after - before
    removed = before - after
    if added:
        changes.append({"kind": "payment_identifier_added",
                        "detail": "New payment identifiers: " + ", ".join(f"{m}:{v}" for m, v in sorted(added)[:5])})
    if removed:
        changes.append({"kind": "payment_identifier_removed",
                        "detail": "Payment identifiers no longer present: " + ", ".join(f"{m}:{v}" for m, v in sorted(removed)[:5])})
    return changes


def recheck(domains: Optional[List[str]] = None, actor: str = "operator") -> Dict:
    init = connect()
    try:
        if domains:
            targets = domains
        else:
            rows = init.execute(
                """SELECT DISTINCT a.domain FROM assessments a
                   LEFT JOIN intel_domains d ON d.domain = a.domain
                   WHERE a.risk_level IN ('High','Critical','Medium') OR d.status IN (?,?,?,?)
                   ORDER BY a.domain""",
                WATCHED_STATUSES,
            ).fetchall()
            targets = [row["domain"] for row in rows]
    finally:
        init.close()

    summary = {"checked": 0, "alerts": [], "domains": targets}
    for domain in targets:
        conn = connect()
        try:
            previous = pipeline.latest_enrichment(conn, domain)
            previous_payments = pipeline.payment_history(conn, domain)
        finally:
            conn.close()

        assessment = pipeline.assess_domain(domain, actor=actor, capture=True)

        conn = connect()
        try:
            current = pipeline.latest_enrichment(conn, domain)
            current_payments = pipeline.payment_history(conn, domain)
            changes = _diff(previous, current or {})
            changes += _payment_changes(previous_payments, current_payments)
            for change in changes:
                if change["kind"] == "first_capture":
                    continue
                conn.execute(
                    "INSERT INTO alerts (domain, kind, detail, created_at) VALUES (?,?,?,?)",
                    (domain, change["kind"], change["detail"], now()),
                )
                summary["alerts"].append({"domain": domain, **change})
            if changes:
                audit(conn, actor, "monitor", "domain", domain, {"changes": [c["kind"] for c in changes]})
            conn.commit()
        finally:
            conn.close()
        summary["checked"] += 1
        summary.setdefault("risk", {})[domain] = assessment.get("risk_pct")
    return summary

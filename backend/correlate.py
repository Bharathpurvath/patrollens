"""Correlation against the Wing's own local intelligence.

Three questions are answered here:
  1. Have we seen this domain before, and what did we do about it?
  2. Does it look like a domain we already know (typo-squat, TLD swap, brand
     inside the label)?
  3. Which other complaints share the same indicators (phone, UPI, handle),
     which is how two cases filed in different districts turn out to be one
     operation?
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from .db import connect, load_json, now
from .extract import label_similarity, lookalikes, registrable_domain

STATUS_LABELS = {
    "blacklist": "Blacklisted",
    "reported": "Previously Reported",
    "watchlist": "Under Monitoring",
    "actioned": "Previously Actioned",
    "whitelist": "Whitelisted / Benign",
}


def seed_intel(csv_path: Path) -> int:
    """Load a known-domain list (domain,status,source,reason) into the database."""
    count = 0
    conn = connect()
    try:
        with open(csv_path, newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                domain = registrable_domain(row.get("domain", "").strip())
                if not domain:
                    continue
                conn.execute(
                    """INSERT INTO intel_domains (domain, status, source, reason, first_seen, last_seen, notes)
                       VALUES (?,?,?,?,?,?,?)
                       ON CONFLICT(domain) DO UPDATE SET
                         status=excluded.status, source=excluded.source, reason=excluded.reason,
                         last_seen=excluded.last_seen, notes=excluded.notes""",
                    (domain, row.get("status", "reported").strip(), row.get("source", "").strip(),
                     row.get("reason", "").strip(), now(), now(), row.get("notes", "").strip()),
                )
                count += 1
        conn.commit()
    finally:
        conn.close()
    return count


def intel_status(conn, domain: str) -> Optional[Dict]:
    row = conn.execute("SELECT * FROM intel_domains WHERE domain = ?", (domain,)).fetchone()
    return dict(row) if row else None


def known_domains(conn) -> List[str]:
    rows = conn.execute("SELECT domain FROM intel_domains").fetchall()
    seen = {r["domain"] for r in rows}
    rows = conn.execute("SELECT DISTINCT normalized FROM indicators WHERE kind = 'domain'").fetchall()
    seen.update(r["normalized"] for r in rows)
    return sorted(seen)


def prior_complaints(conn, indicator_kind: str, value: str, exclude: Iterable[str] = ()) -> List[Dict]:
    exclude = set(exclude)
    rows = conn.execute(
        """SELECT i.complaint_id, i.kind, i.normalized, c.received_date, c.district, c.category
           FROM indicators i LEFT JOIN complaints c ON c.complaint_id = i.complaint_id
           WHERE i.kind = ? AND i.normalized = ? ORDER BY c.received_date""",
        (indicator_kind, value),
    ).fetchall()
    return [dict(r) for r in rows if r["complaint_id"] not in exclude]


def domain_profile(conn, domain: str) -> Dict:
    """Everything the correlation step knows about one domain."""
    base = registrable_domain(domain)
    intel = intel_status(conn, base)
    complaints = prior_complaints(conn, "domain", base)
    shared = {}
    for row in complaints:
        cid = row["complaint_id"]
        for ind in conn.execute(
            "SELECT kind, normalized FROM indicators WHERE complaint_id = ? AND kind != 'domain'", (cid,)
        ):
            shared.setdefault(ind["kind"], set()).add(ind["normalized"])

    known = [k for k in known_domains(conn) if k != base]
    look = lookalikes(base, known)
    similar = []
    for known_domain, technique in look:
        similar.append({
            "domain": known_domain,
            "technique": technique,
            "status": (intel_status(conn, known_domain) or {}).get("status", "reported"),
        })

    status = (intel or {}).get("status")
    if status is None and complaints:
        status = "reported"
    return {
        "domain": base,
        "status": status,
        "status_label": STATUS_LABELS.get(status or "", "New"),
        "intel": intel,
        "complaints": complaints,
        "complaint_ids": sorted({c["complaint_id"] for c in complaints}),
        "shared_indicators": {k: sorted(v) for k, v in shared.items()},
        "similar_domains": similar,
    }


def cross_case_links(conn, complaint_id: str) -> List[Dict]:
    """Other complaints that share any indicator with this one."""
    links: List[Dict] = []
    mine = conn.execute(
        "SELECT kind, normalized FROM indicators WHERE complaint_id = ?", (complaint_id,)
    ).fetchall()
    for ind in mine:
        rows = conn.execute(
            """SELECT DISTINCT complaint_id FROM indicators
               WHERE kind = ? AND normalized = ? AND complaint_id != ?""",
            (ind["kind"], ind["normalized"], complaint_id),
        ).fetchall()
        for row in rows:
            links.append({"complaint_id": row["complaint_id"], "kind": ind["kind"], "value": ind["normalized"]})
    return links

"""SQLite storage for PatrolLens.

A single local database file holds complaints, extracted indicators, enrichment
records, assessments, alerts and an append-only audit log. No network service is
required, which matches the "fully local deployment" condition in the problem
statement.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Iterable, Optional

from .config import DB_PATH, ensure_dirs

SCHEMA = """
CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT UNIQUE NOT NULL,
    received_date TEXT,
    category TEXT,
    district TEXT,
    station TEXT,
    additional_info TEXT,
    suspect_name TEXT,
    suspect_phone TEXT,
    suspect_account TEXT,
    source_file TEXT,
    source_row INTEGER,
    ingested_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS indicators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    value TEXT NOT NULL,
    normalized TEXT NOT NULL,
    char_start INTEGER,
    char_end INTEGER,
    snippet TEXT,
    confidence REAL DEFAULT 0.9,
    extractor TEXT DEFAULT 'rules',
    created_at TEXT NOT NULL,
    UNIQUE(complaint_id, kind, normalized)
);
CREATE INDEX IF NOT EXISTS idx_ind_kind ON indicators(kind);
CREATE INDEX IF NOT EXISTS idx_ind_norm ON indicators(normalized);

CREATE TABLE IF NOT EXISTS intel_domains (
    domain TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    source TEXT,
    reason TEXT,
    first_seen TEXT,
    last_seen TEXT,
    notes TEXT,
    confidence TEXT,
    feed_date TEXT
);

CREATE TABLE IF NOT EXISTS enrichments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT NOT NULL,
    checked_at TEXT NOT NULL,
    http_status INTEGER,
    final_url TEXT,
    redirect_chain TEXT,
    page_title TEXT,
    snapshot_path TEXT,
    snapshot_sha256 TEXT,
    screenshot_path TEXT,
    visible_text TEXT,
    resolved_ips TEXT,
    nameservers TEXT,
    mx_records TEXT,
    asn TEXT,
    org TEXT,
    tls_issuer TEXT,
    tls_not_before TEXT,
    tls_not_after TEXT,
    tls_fingerprint TEXT,
    rdap_registrar TEXT,
    rdap_created TEXT,
    rdap_expires TEXT,
    rdap_status TEXT,
    rdap_abuse_email TEXT,
    failure_reason TEXT,
    signals TEXT,
    pages TEXT,
    snapshots TEXT
);
CREATE INDEX IF NOT EXISTS idx_enr_domain ON enrichments(domain, checked_at);

CREATE TABLE IF NOT EXISTS payment_findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT NOT NULL,
    mode TEXT NOT NULL,
    value TEXT,
    evidence TEXT,
    detail TEXT,
    checked_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_pay_domain ON payment_findings(domain);

CREATE TABLE IF NOT EXISTS assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT NOT NULL,
    complaint_ids TEXT,
    website_type TEXT,
    fraud_type TEXT,
    ai_confidence REAL,
    payment_risk_pct REAL,
    red_flag_count INTEGER,
    applicable_criteria INTEGER,
    risk_pct REAL,
    risk_level TEXT,
    flags TEXT,
    reasons TEXT,
    group_scores TEXT,
    action_recommended TEXT,
    human_status TEXT DEFAULT 'pending',
    reviewer TEXT,
    reviewed_at TEXT,
    remarks TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_assess_domain ON assessments(domain, created_at);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT NOT NULL,
    kind TEXT NOT NULL,
    detail TEXT,
    created_at TEXT NOT NULL,
    acknowledged INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS notices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT NOT NULL,
    assessment_id INTEGER,
    reference TEXT,
    docx_path TEXT,
    pdf_path TEXT,
    created_by TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY,
    display_name TEXT,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    active INTEGER DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    username TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    ip TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    object_type TEXT,
    object_id TEXT,
    detail TEXT
);
"""


def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    ensure_dirs()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


MIGRATIONS = {
    "enrichments": {"pages": "TEXT", "snapshots": "TEXT", "tls_fingerprint": "TEXT"},
    "assessments": {"group_scores": "TEXT", "reviewer_type": "TEXT"},
    "intel_domains": {"confidence": "TEXT", "feed_date": "TEXT"},
    "notices": {"reference": "TEXT"},
}


def _migrate(conn: sqlite3.Connection) -> None:
    """Add columns introduced after a database was first created."""
    for table, columns in MIGRATIONS.items():
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        for column, sql_type in columns.items():
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}")


def init_db() -> None:
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        _migrate(conn)
        conn.commit()
    finally:
        conn.close()


def audit(conn: sqlite3.Connection, actor: str, action: str, object_type: str = "",
          object_id: str = "", detail: Any = "") -> None:
    """Append an audit entry. The log is never updated or deleted by the app."""
    if not isinstance(detail, str):
        detail = json.dumps(detail, ensure_ascii=False, default=str)
    conn.execute(
        "INSERT INTO audit_log (ts, actor, action, object_type, object_id, detail) "
        "VALUES (?,?,?,?,?,?)",
        (now(), actor, action, object_type, object_id, detail),
    )


def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> list:
    return [dict(row) for row in rows]


def load_json(value: Optional[str], default: Any = None) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default

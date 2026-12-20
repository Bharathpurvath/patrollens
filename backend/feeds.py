"""Threat-intelligence feed connectors.

The problem statement asks for blacklist checks against "authorised and
configurable intelligence sources", with the source, date, reason and
confidence recorded for every match. This module is the connector layer: it
pulls a public feed, keeps only the domain, and writes it into the local
register with its provenance.

Two public feeds are supported:

* OpenPhish - plain list of active phishing URLs.
* Phishing Army - a community blocklist of phishing domains, one host per line.

URLhaus moved its bulk exports behind an API key in October 2026, so it is not
wired in; adding it would mean storing a key on the workstation.

Both are fetched by the officer on demand; nothing is fetched in the background
and the application keeps working with whatever was last imported. Domains from
a feed are **never visited**: a feed entry is intelligence about a domain, not an
invitation to open it.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Dict, List, Tuple
from urllib.parse import urlparse

import requests

from .extract import registrable_domain

FEEDS = {
    "phishing_army": {
        "name": "Phishing Army blocklist",
        "url": "https://phishing.army/download/phishing_army_blocklist_extended.txt",
        "confidence": "Medium - community aggregation of several phishing feeds",
        "reason": "Listed on the Phishing Army community blocklist",
    },
    "openphish": {
        "name": "OpenPhish public feed",
        "url": "https://openphish.com/feed.txt",
        "confidence": "Medium - automated phishing detection, unreviewed",
        "reason": "Listed by OpenPhish as an active phishing URL",
    },
}


def _domains_from_urlhaus(text: str) -> List[str]:
    domains = set()
    reader = csv.reader(io.StringIO(text))
    for row in reader:
        if not row or row[0].startswith("#") or len(row) < 3:
            continue
        candidate = row[2].strip().strip('"')
        host = urlparse(candidate).hostname or ""
        if host:
            domains.add(registrable_domain(host))
    return sorted(domains)


def _domains_from_openphish(text: str) -> List[str]:
    domains = set()
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        host = urlparse(line).hostname or ""
        if host:
            domains.add(registrable_domain(host))
    return sorted(domains)


def _domains_from_hostlist(text: str) -> List[str]:
    """A plain host-per-line list (Phishing Army and similar)."""
    domains = set()
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "://" in line:
            host = urlparse(line).hostname or ""
        else:
            host = line.split("/")[0].split()[0]
        if host and "." in host:
            domains.add(registrable_domain(host.lower()))
    return sorted(domains)


PARSERS = {
    "phishing_army": _domains_from_hostlist,
    "openphish": _domains_from_openphish,
}


def parse(source: str, text: str) -> List[str]:
    parser = PARSERS.get(source)
    if not parser:
        raise ValueError(f"Unknown feed: {source}")
    return parser(text)


def fetch(source: str, timeout: int = 25) -> Tuple[str, List[str]]:
    """Download a feed and return its raw text plus the domains it names."""
    feed = FEEDS.get(source)
    if not feed:
        raise ValueError(f"Unknown feed: {source}")
    response = requests.get(feed["url"], timeout=timeout,
                            headers={"User-Agent": "PatrolLens/0.1 (threat feed import)"})
    response.raise_for_status()
    text = response.text
    return text, parse(source, text)


def import_domains(conn, source: str, domains: List[str], max_entries: int = 2000) -> int:
    """Write feed domains into the local register, keeping provenance."""
    feed = FEEDS[source]
    stamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    count = 0
    for domain in domains[:max_entries]:
        if not domain or "." not in domain:
            continue
        conn.execute(
            """INSERT INTO intel_domains (domain, status, source, reason, first_seen, last_seen,
                                          notes, confidence, feed_date)
               VALUES (?,?,?,?,?,?,?,?,?)
               ON CONFLICT(domain) DO UPDATE SET
                 status = CASE WHEN intel_domains.status = 'whitelist'
                               THEN intel_domains.status ELSE excluded.status END,
                 source = excluded.source,
                 reason = excluded.reason,
                 last_seen = excluded.last_seen,
                 confidence = excluded.confidence,
                 feed_date = excluded.feed_date""",
            (domain, "blacklist", feed["name"], feed["reason"], stamp, stamp,
             "Imported from a public feed", feed["confidence"], stamp),
        )
        count += 1
    return count


def refresh(conn, sources: List[str]) -> Dict:
    """Fetch and import each requested feed. Returns a per-feed summary."""
    summary = {"imported": 0, "feeds": []}
    for source in sources:
        try:
            _text, domains = fetch(source)
            written = import_domains(conn, source, domains)
            summary["feeds"].append({
                "source": source, "name": FEEDS[source]["name"],
                "domains": len(domains), "written": written, "ok": True,
            })
            summary["imported"] += written
        except Exception as error:  # noqa: BLE001 - reported, never fatal
            summary["feeds"].append({
                "source": source, "name": FEEDS.get(source, {}).get("name", source),
                "ok": False, "error": str(error)[:200],
            })
    return summary

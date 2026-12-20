"""Infrastructure correlation.

Domains that share hosting, nameservers or a certificate usually belong to one
operation even when the names look unrelated. This module groups the domains in
the case file by those three signals so an officer can see the cluster instead
of opening each domain one by one.

Loopback and private addresses are ignored: in the offline demo every replica
resolves to 127.0.0.1, and clustering on that would say nothing.
"""
from __future__ import annotations

import ipaddress
from typing import Dict, List

from .db import connect, load_json


def _is_public(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return not (address.is_private or address.is_loopback or address.is_link_local)


def clusters() -> Dict:
    """Group captured domains by shared IP, nameserver set and certificate."""
    conn = connect()
    try:
        rows = conn.execute(
            """SELECT e.domain, e.resolved_ips, e.nameservers, e.tls_issuer, e.org,
                      MAX(e.checked_at) AS last_seen
               FROM enrichments e
               GROUP BY e.domain"""
        ).fetchall()
    finally:
        conn.close()

    by_ip: Dict[str, set] = {}
    by_ns: Dict[str, set] = {}
    by_cert: Dict[str, set] = {}
    for row in rows:
        domain = row["domain"]
        for ip in load_json(row["resolved_ips"], []) or []:
            if _is_public(ip):
                by_ip.setdefault(ip, set()).add(domain)
        nameservers = sorted(load_json(row["nameservers"], []) or [])
        if len(nameservers) >= 2:
            by_ns.setdefault(" ".join(nameservers), set()).add(domain)
        if row["tls_issuer"]:
            by_cert.setdefault(str(row["tls_issuer"]), set()).add(domain)

    def pack(kind: str, label: str, groups: Dict[str, set]) -> List[Dict]:
        out = []
        for key, domains in groups.items():
            if len(domains) < 2:
                continue
            out.append({"kind": kind, "key": key, "label": label,
                        "domains": sorted(domains), "size": len(domains)})
        return sorted(out, key=lambda item: item["size"], reverse=True)

    result = {
        "shared_ip": pack("shared_ip", "Domains on the same public IP address", by_ip),
        "shared_nameservers": pack("shared_nameservers", "Domains on the same nameservers", by_ns),
        "shared_certificate": pack("shared_certificate", "Domains on the same certificate issuer", by_cert),
    }
    result["total_clusters"] = sum(len(value) for key, value in result.items() if key != "total_clusters")
    return result


def domain_clusters(domain: str) -> List[Dict]:
    """Clusters this one domain belongs to."""
    found = []
    for group in clusters().values():
        if not isinstance(group, list):
            continue
        for cluster in group:
            if domain in cluster["domains"]:
                found.append({**cluster, "domains": [d for d in cluster["domains"] if d != domain]})
    return found

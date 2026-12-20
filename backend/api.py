"""HTTP API for PatrolLens.

Run with:
    uvicorn backend.api:app --port 8000
or:
    python -m backend.api

The API is deliberately small: ingest a file, list what came out of it, capture
and score a website, record a human decision, draft a notice, run monitoring,
export the consolidated record.
"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import List, Optional

import yaml
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import auth, enrich, feeds, infrastructure, llm, monitor, notices, pipeline
from .config import BASE_DIR, CONFIG, CONFIG_PATH, DATA_DIR, DOCS_DIR, reload_config
from .correlate import seed_intel
from .db import audit, connect, init_db, load_json, now, rows_to_dicts
from .extract import registrable_domain

app = FastAPI(title="PatrolLens", version=CONFIG["app"]["version"],
              description="Agentic AI console for cyber patrolling and digital intelligence (prototype).")

REVIEW_STATUSES = {"confirmed", "rejected", "requires_examination", "benign"}


def operator(request: Request) -> str:
    """The name written against every audited action: the signed-in user."""
    user = getattr(request.state, "user", None)
    if user:
        return user["username"]
    return request.headers.get("x-operator", "operator").strip() or "operator"


class ReviewBody(BaseModel):
    status: str
    remarks: str = ""
    reviewer: str = ""
    website_type: Optional[str] = None


class AssessBody(BaseModel):
    capture: bool = True


class FeedBody(BaseModel):
    sources: List[str] = ["openphish", "phishing_army"]


class ConfigBody(BaseModel):
    payment_flags: Optional[dict] = None
    website_flags: Optional[dict] = None
    risk: Optional[dict] = None


PUBLIC_PATHS = {"/api/health", "/api/auth/login"}


def action_for(path: str, method: str) -> str:
    """Map a request onto the permission the role table understands."""
    if path.startswith("/api/users"):
        return "users"
    if path.startswith("/api/audit"):
        return "audit"
    if path.startswith("/api/export"):
        return "export"
    if path.startswith("/api/ingest") or path.startswith("/api/demo") or path.startswith("/api/intel/seed"):
        return "ingest"
    if path.startswith("/api/intel/feeds"):
        return "feeds"
    if path.startswith("/api/monitor") or "/acknowledge" in path:
        return "monitor"
    if path.endswith("/assess"):
        return "assess"
    if path.endswith("/review"):
        return "review"
    if path.endswith("/notice"):
        return "notice"
    return "read"


@app.middleware("http")
async def require_session(request: Request, call_next):
    """Every API route except health and login needs a session, and the role on
    that session decides what the route may do."""
    path = request.url.path
    if not path.startswith("/api/") or path in PUBLIC_PATHS:
        return await call_next(request)
    token = request.cookies.get(auth.SESSION_COOKIE, "")
    user = auth.session_user(token)
    if not user:
        return JSONResponse({"detail": "Sign in to continue."}, status_code=401)
    action = action_for(path, request.method)
    if not auth.permitted(user["role"], action):
        return JSONResponse(
            {"detail": f"The {auth.ROLE_LABELS.get(user['role'], user['role'])} role cannot perform this action."},
            status_code=403,
        )
    request.state.user = user
    return await call_next(request)


class LoginBody(BaseModel):
    username: str
    password: str


class UserBody(BaseModel):
    username: str
    password: str
    role: str
    display_name: str = ""


@app.post("/api/auth/login")
def auth_login(body: LoginBody, request: Request):
    result = auth.login(body.username, body.password,
                        ip=request.client.host if request.client else "")
    if not result:
        raise HTTPException(status_code=401, detail="Wrong username or password.")
    response = JSONResponse({
        "username": result["username"], "role": result["role"],
        "display_name": result["display_name"], "expires_at": result["expires_at"],
    })
    response.set_cookie(auth.SESSION_COOKIE, result["token"], httponly=True,
                        samesite="strict", max_age=auth.SESSION_HOURS * 3600, path="/")
    return response


@app.post("/api/auth/logout")
def auth_logout(request: Request):
    token = request.cookies.get(auth.SESSION_COOKIE, "")
    user = getattr(request.state, "user", None)
    auth.logout(token, actor=(user or {}).get("username", ""))
    response = JSONResponse({"signed_out": True})
    response.delete_cookie(auth.SESSION_COOKIE, path="/")
    return response


@app.get("/api/auth/me")
def auth_me(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    return {"username": user["username"], "role": user["role"],
            "role_label": auth.ROLE_LABELS.get(user["role"], user["role"]),
            "display_name": user["display_name"]}


@app.get("/api/users")
def users_list() -> dict:
    return {"users": auth.list_users(), "roles": auth.ROLE_LABELS}


@app.post("/api/users")
def users_create(body: UserBody, request: Request) -> dict:
    try:
        created = auth.create_user(body.username, body.password, body.role,
                                   body.display_name, actor=operator(request))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return created


@app.on_event("startup")
def _startup() -> None:
    init_db()
    credentials = auth.bootstrap_users()
    if credentials:
        path = DATA_DIR / "initial_credentials.txt"
        path.write_text(
            "PatrolLens first-run accounts\n"
            "Change these before the application is used on real work.\n\n"
            + "".join(f"{role:24s} {username:12s} {password}\n"
                      for role, (username, password) in credentials.items()),
            encoding="utf-8",
        )
        try:
            path.chmod(0o600)
        except OSError:
            pass


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "app": CONFIG["app"], "llm": llm.status()}


@app.get("/api/stats")
def stats() -> dict:
    return pipeline.stats()


@app.post("/api/ingest")
async def ingest(request: Request, file: UploadFile = File(...)) -> dict:
    data = await file.read()
    try:
        summary = pipeline.process_file(file.filename or "upload.xlsx", data, actor=operator(request))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return summary


@app.post("/api/intel/seed")
def intel_seed(request: Request, path: Optional[str] = None) -> dict:
    target = Path(path) if path else BASE_DIR / "sample_data" / "known_domains.csv"
    if not target.exists():
        raise HTTPException(status_code=404, detail=f"Intelligence file not found: {target}")
    count = seed_intel(target)
    conn = connect()
    try:
        audit(conn, operator(request), "seed_intel", "file", str(target), {"domains": count})
        conn.commit()
    finally:
        conn.close()
    return {"seeded": count, "file": str(target)}


@app.post("/api/demo/seed")
def demo_seed(request: Request) -> dict:
    """Load the synthetic sample: intelligence list, complaints, then assess every domain."""
    actor = operator(request)
    intel_count = seed_intel(BASE_DIR / "sample_data" / "known_domains.csv")
    sample = BASE_DIR / "sample_data" / "ncrp_complaints_sample.xlsx"
    if not sample.exists():
        raise HTTPException(status_code=404, detail="Sample dataset missing.")
    summary = pipeline.process_file(sample.name, sample.read_bytes(), actor=actor)
    results = []
    for domain in summary["domains"]:
        assessment = pipeline.assess_domain(domain, actor=actor, capture=True)
        results.append({"domain": domain, "risk_pct": assessment["risk_pct"],
                        "risk_level": assessment["risk_level"],
                        "website_type": assessment["website_type_label"],
                        "action": assessment["action_recommended"]})
    return {"intel_seeded": intel_count, "ingest": summary, "assessed": results}


@app.get("/api/intel")
def intel_register(limit: int = 300) -> dict:
    conn = connect()
    try:
        rows = conn.execute(
            """SELECT domain, status, source, reason, confidence, first_seen, last_seen, feed_date
               FROM intel_domains ORDER BY last_seen DESC LIMIT ?""", (limit,)
        ).fetchall()
        counts = conn.execute(
            "SELECT status, COUNT(*) AS n FROM intel_domains GROUP BY status ORDER BY n DESC"
        ).fetchall()
        return {"entries": rows_to_dicts(rows), "by_status": rows_to_dicts(counts),
                "available_feeds": {key: value["name"] for key, value in feeds.FEEDS.items()}}
    finally:
        conn.close()


@app.post("/api/intel/feeds/refresh")
def intel_feeds(body: FeedBody, request: Request) -> dict:
    conn = connect()
    try:
        summary = feeds.refresh(conn, body.sources)
        audit(conn, operator(request), "feed_import", "intel", ",".join(body.sources), summary)
        conn.commit()
        return summary
    finally:
        conn.close()


class CaptureBody(BaseModel):
    domains: List[str] = infrastructure.REFERENCE_DOMAINS


@app.get("/api/infrastructure")
def infrastructure_clusters() -> dict:
    return infrastructure.clusters()


@app.post("/api/infrastructure/capture")
def infrastructure_capture(body: CaptureBody, request: Request) -> dict:
    """Capture a reference set for infrastructure correlation only.

    These domains are never scored as suspects and never enter the patrolling
    queue: they exist so the officer can see what shared hosting, nameservers and
    certificates look like on real infrastructure. The default set is the three
    IANA-reserved documentation domains, which genuinely share nameservers.
    """
    actor = operator(request)
    results = []
    conn = connect()
    try:
        for domain in body.domains:
            base = registrable_domain(domain)
            record = enrich.enrich_domain(base)
            pipeline.record_enrichment(conn, record)
            results.append({
                "domain": base,
                "http_status": record.get("http_status"),
                "final_url": record.get("final_url"),
                "nameservers": record.get("nameservers"),
                "certificate": record.get("tls_issuer"),
                "failure_reason": record.get("failure_reason"),
            })
        audit(conn, actor, "capture_reference", "infrastructure", ",".join(body.domains),
              {"captured": len(results)})
        conn.commit()
    finally:
        conn.close()
    return {"captured": results, "clusters": infrastructure.clusters()}


@app.get("/api/queue")
def queue() -> dict:
    return {"domains": pipeline.queue()}


@app.get("/api/domains/{domain}")
def domain_detail(domain: str) -> dict:
    return pipeline.domain_record(domain)


@app.post("/api/domains/{domain}/assess")
def domain_assess(domain: str, body: AssessBody, request: Request) -> dict:
    result = pipeline.assess_domain(domain, actor=operator(request), capture=body.capture)
    result.pop("enrichment", None)
    return result


@app.post("/api/domains/{domain}/review")
def domain_review(domain: str, body: ReviewBody, request: Request) -> dict:
    if body.status not in REVIEW_STATUSES:
        raise HTTPException(status_code=400,
                            detail=f"status must be one of {sorted(REVIEW_STATUSES)}")
    actor = body.reviewer.strip() or operator(request)
    base = registrable_domain(domain)
    conn = connect()
    try:
        row = conn.execute(
            "SELECT id FROM assessments WHERE domain = ? ORDER BY created_at DESC, id DESC LIMIT 1",
            (base,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="No assessment to review for this domain.")
        if body.website_type:
            conn.execute(
                "UPDATE assessments SET human_status = ?, reviewer = ?, reviewed_at = ?, remarks = ?, "
                "reviewer_type = ? WHERE id = ?",
                (body.status, actor, now(), body.remarks, body.website_type, row["id"]),
            )
        else:
            conn.execute(
                "UPDATE assessments SET human_status = ?, reviewer = ?, reviewed_at = ?, remarks = ? WHERE id = ?",
                (body.status, actor, now(), body.remarks, row["id"]),
            )
        audit(conn, actor, "review", "domain", base,
              {"assessment_id": row["id"], "status": body.status, "remarks": body.remarks,
               "reviewer_type": body.website_type})
        conn.commit()
    finally:
        conn.close()
    return {"domain": base, "status": body.status, "reviewer": actor,
            "reviewer_type": body.website_type}


@app.post("/api/domains/{domain}/notice")
def domain_notice(domain: str, request: Request) -> dict:
    try:
        result = notices.build_notice(registrable_domain(domain), actor=operator(request))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    name = Path(result["docx"]).name
    pdf_name = Path(result["pdf"]).name
    return {**result, "docx_download": f"/api/download/{name}", "pdf_download": f"/api/download/{pdf_name}"}


@app.get("/api/download/{filename}")
def download(filename: str) -> FileResponse:
    path = (DOCS_DIR / filename).resolve()
    if DOCS_DIR.resolve() not in path.parents or not path.exists():
        raise HTTPException(status_code=404, detail="File not found.")
    return FileResponse(str(path), filename=path.name)


@app.get("/api/evidence/{domain}/{filename}")
def evidence(domain: str, filename: str) -> FileResponse:
    """Serve a captured snapshot or screenshot for the current case file."""
    from .config import EVIDENCE_DIR

    folder = (EVIDENCE_DIR / domain.replace("/", "_")).resolve()
    path = (folder / filename).resolve()
    if folder not in path.parents or not path.exists():
        raise HTTPException(status_code=404, detail="Evidence file not found.")
    return FileResponse(str(path), filename=path.name)


@app.post("/api/monitor/run")
def monitor_run(request: Request, domains: Optional[List[str]] = None) -> dict:
    return monitor.recheck(domains, actor=operator(request))


@app.get("/api/alerts")
def alerts(acknowledged: bool = False) -> dict:
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT * FROM alerts WHERE acknowledged = ? ORDER BY created_at DESC LIMIT 200",
            (1 if acknowledged else 0,),
        ).fetchall()
        return {"alerts": rows_to_dicts(rows)}
    finally:
        conn.close()


@app.post("/api/alerts/{alert_id}/acknowledge")
def acknowledge(alert_id: int, request: Request) -> dict:
    conn = connect()
    try:
        conn.execute("UPDATE alerts SET acknowledged = 1 WHERE id = ?", (alert_id,))
        audit(conn, operator(request), "acknowledge_alert", "alert", str(alert_id))
        conn.commit()
    finally:
        conn.close()
    return {"acknowledged": alert_id}


@app.get("/api/complaints")
def complaints(limit: int = 200) -> dict:
    conn = connect()
    try:
        rows = conn.execute(
            """SELECT c.*,
                      (SELECT COUNT(*) FROM indicators i WHERE i.complaint_id = c.complaint_id) AS indicator_count
               FROM complaints c ORDER BY c.received_date DESC LIMIT ?""",
            (limit,),
        ).fetchall()
        return {"complaints": rows_to_dicts(rows)}
    finally:
        conn.close()


@app.get("/api/complaints/{complaint_id}")
def complaint_detail(complaint_id: str) -> dict:
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Complaint not found.")
        indicators = conn.execute(
            "SELECT * FROM indicators WHERE complaint_id = ? ORDER BY kind", (complaint_id,)
        ).fetchall()
        return {"complaint": dict(row), "indicators": rows_to_dicts(indicators)}
    finally:
        conn.close()


@app.get("/api/audit")
def audit_log(limit: int = 200) -> dict:
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return {"entries": rows_to_dicts(rows)}
    finally:
        conn.close()


@app.get("/api/export/records.csv")
def risk_label(website_type: str) -> str:
    from .risk import TYPE_LABELS

    return TYPE_LABELS.get(website_type or "", website_type or "")


def export_records() -> PlainTextResponse:
    """The consolidated record per website, in the field order of the problem statement."""
    conn = connect()
    try:
        rows = conn.execute(
            """SELECT a.*, e.final_url, e.http_status, e.snapshot_sha256, e.rdap_registrar,
                      e.rdap_created, e.resolved_ips, e.tls_issuer, e.failure_reason
               FROM assessments a
               LEFT JOIN enrichments e ON e.domain = a.domain
               WHERE a.id IN (SELECT MAX(id) FROM assessments GROUP BY domain)
               ORDER BY a.risk_pct DESC"""
        ).fetchall()
    finally:
        conn.close()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "Complaint IDs", "Domain", "Final URL", "HTTP status", "Website type", "Fraud category",
        "Blacklist status", "Domain age source", "Hosting IP", "TLS issuer", "Payment risk %",
        "Red flag count", "Applicable criteria", "Risk %", "Risk level", "AI confidence",
        "Evidence available", "Evidence SHA-256", "Human verification", "Reviewer", "Remarks",
        "Action recommended", "Date/time",
    ])
    for row in rows:
        intel_status = ""
        conn = connect()
        try:
            intel = conn.execute("SELECT status FROM intel_domains WHERE domain = ?", (row["domain"],)).fetchone()
            intel_status = intel["status"] if intel else "not found"
        finally:
            conn.close()
        writer.writerow([
            ", ".join(load_json(row["complaint_ids"], [])),
            row["domain"], row["final_url"] or "", row["http_status"] or "",
            risk_label(row["website_type"]), row["fraud_type"] or "", intel_status,
            row["rdap_created"] or "", row["resolved_ips"] or "", row["tls_issuer"] or "",
            row["payment_risk_pct"], row["red_flag_count"], row["applicable_criteria"],
            row["risk_pct"], row["risk_level"], row["ai_confidence"],
            "Yes" if row["snapshot_sha256"] else "No", row["snapshot_sha256"] or "",
            row["human_status"], row["reviewer"] or "", row["remarks"] or "",
            row["action_recommended"], row["created_at"],
        ])
    return PlainTextResponse(buffer.getvalue(), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=patrollens_records.csv"})


@app.get("/api/export/records.xlsx")
def export_records_xlsx() -> FileResponse:
    """The same consolidated record as the CSV, as a workbook an officer can file."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    conn = connect()
    try:
        rows = conn.execute(
            """SELECT a.*, e.final_url, e.http_status, e.snapshot_sha256, e.rdap_registrar,
                      e.rdap_created, e.resolved_ips, e.tls_issuer
               FROM assessments a LEFT JOIN enrichments e ON e.domain = a.domain
               WHERE a.id IN (SELECT MAX(id) FROM assessments GROUP BY domain)
               ORDER BY a.risk_pct DESC"""
        ).fetchall()
    finally:
        conn.close()

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Website records"
    headers = ["Complaint IDs", "Domain", "Final URL", "HTTP status", "Website type",
               "Fraud category", "Blacklist status", "Registered", "Hosting IP", "TLS issuer",
               "Payment risk %", "Red flags", "Criteria evaluated", "Risk %", "Risk level",
               "AI confidence", "Evidence SHA-256", "Human verification", "Reviewer",
               "Remarks", "Action recommended", "Date/time"]
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        conn = connect()
        try:
            intel = conn.execute("SELECT status FROM intel_domains WHERE domain = ?",
                                 (row["domain"],)).fetchone()
        finally:
            conn.close()
        sheet.append([
            ", ".join(load_json(row["complaint_ids"], [])), row["domain"], row["final_url"] or "",
            row["http_status"] or "", risk_label(row["website_type"]), row["fraud_type"] or "",
            intel["status"] if intel else "not found", row["rdap_created"] or "",
            row["resolved_ips"] or "", row["tls_issuer"] or "", row["payment_risk_pct"],
            row["red_flag_count"], row["applicable_criteria"], row["risk_pct"], row["risk_level"],
            row["ai_confidence"], row["snapshot_sha256"] or "", row["human_status"],
            row["reviewer"] or "", row["remarks"] or "", row["action_recommended"], row["created_at"],
        ])
    widths = [26, 26, 34, 10, 30, 22, 14, 20, 20, 26, 12, 10, 12, 10, 12, 12, 44, 16, 16, 30, 24, 22]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[chr(64 + index)].width = width

    target = DOCS_DIR / "patrollens_records.xlsx"
    workbook.save(str(target))
    return FileResponse(str(target), filename=target.name)


@app.get("/api/config")
def get_config() -> dict:
    return CONFIG


@app.put("/api/config")
def put_config(body: ConfigBody, request: Request) -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as handle:
        current = yaml.safe_load(handle) or {}
    if body.payment_flags:
        current.setdefault("payment_flags", {}).update(body.payment_flags)
    if body.website_flags:
        current.setdefault("website_flags", {}).update(body.website_flags)
    if body.risk:
        current.setdefault("risk", {}).update(body.risk)
    with open(CONFIG_PATH, "w", encoding="utf-8") as handle:
        yaml.safe_dump(current, handle, sort_keys=False)
    reload_config()
    conn = connect()
    try:
        audit(conn, operator(request), "config_update", "config", "scoring.yaml",
              {"payment_flags": body.payment_flags, "website_flags": body.website_flags, "risk": body.risk})
        conn.commit()
    finally:
        conn.close()
    return {"updated": True}


# --------------------------------------------------------------------------- #
# Front end
# --------------------------------------------------------------------------- #

DIST = BASE_DIR / "frontend" / "dist"
if DIST.exists():
    app.mount("/", StaticFiles(directory=str(DIST), html=True), name="ui")


def main() -> None:
    import uvicorn

    uvicorn.run("backend.api:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()

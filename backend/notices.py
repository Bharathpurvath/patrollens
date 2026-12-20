"""Draft Section 79(3)(b) blocking / takedown notices.

The notice is a draft for an authorised officer. The application refuses to
produce one until a human has confirmed the classification of the website, which
is the condition the problem statement sets: AI output is decision support and
enforcement follows human verification.

Outputs: DOCX and PDF, both written to data/documents/.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from .config import DOCS_DIR, ensure_dirs
from .db import connect, load_json, now

TEMPLATES = {
    "phishing": (
        "The website is a phishing page that impersonates a financial service and "
        "collects account credentials, card details and one-time passwords from members of "
        "the public. It has no legitimate relationship with the entity whose identity it "
        "displays."
    ),
    "fake_investment": (
        "The website presents itself as an investment or trading platform and promises "
        "returns that no registered intermediary offers, collecting funds to accounts and "
        "wallets that cannot be traced to a registered entity."
    ),
    "fake_loan": (
        "The website advertises instant loans and collects advance processing fees from "
        "applicants without disbursing any loan. It is not a registered lender or a "
        "regulated entity."
    ),
    "fake_job": (
        "The website advertises employment and collects registration or identity-card fees "
        "from job seekers. No genuine employer relationship exists."
    ),
    "fake_ecommerce": (
        "The website operates a fraudulent storefront that collects payment for goods it "
        "never delivers."
    ),
    "fake_customer_care": (
        "The website and the contact details it publishes impersonate the customer-care "
        "channel of a financial service, and are used to obtain card details and one-time "
        "passwords."
    ),
    "fake_utility": (
        "The website impersonates a utility or government payment portal and collects money "
        "under the threat of disconnection of services."
    ),
    "crypto_scam": (
        "The website solicits payment in virtual digital assets to wallets it controls, with "
        "no underlying service and no traceable beneficiary."
    ),
    "undetermined": (
        "The website shows multiple indicators of a fraudulent scheme as recorded in the "
        "evidence annexed to this notice and requires blocking pending examination."
    ),
}

DEFAULT_TEMPLATE = TEMPLATES["undetermined"]

TYPE_LABEL_TEXT = {
    "phishing": "Phishing website",
    "fake_investment": "Fake investment / trading website",
    "fake_loan": "Fake loan website",
    "fake_job": "Fake job / recruitment website",
    "fake_ecommerce": "Fake e-commerce website",
    "fake_customer_care": "Fake customer-care website",
    "fake_utility": "Fake utility / government payment website",
    "crypto_scam": "Cryptocurrency scam website",
    "undetermined": "Suspicious website - category undetermined",
}


def _reference(domain: str) -> str:
    import hashlib

    stamp = datetime.now().strftime("%Y%m%d")
    digest = hashlib.sha256(f"{domain}:{stamp}".encode()).hexdigest()[:6].upper()
    return f"CCW/BLOCK/{datetime.now().year}/{stamp}-{digest}"


def _context(domain: str) -> Dict:
    conn = connect()
    try:
        assessment = conn.execute(
            "SELECT * FROM assessments WHERE domain = ? ORDER BY created_at DESC, id DESC LIMIT 1",
            (domain,),
        ).fetchone()
        enrichment = conn.execute(
            "SELECT * FROM enrichments WHERE domain = ? ORDER BY checked_at DESC, id DESC LIMIT 1",
            (domain,),
        ).fetchone()
        complaints = conn.execute(
            "SELECT complaint_id, received_date, district, category FROM complaints WHERE complaint_id IN "
            "(SELECT complaint_id FROM indicators WHERE kind = 'domain' AND normalized = ?)",
            (domain,),
        ).fetchall()
    finally:
        conn.close()
    return {
        "assessment": dict(assessment) if assessment else None,
        "enrichment": dict(enrichment) if enrichment else None,
        "complaints": [dict(row) for row in complaints],
    }


def build_notice(domain: str, actor: str = "operator") -> Dict:
    context = _context(domain)
    assessment = context["assessment"]
    if not assessment:
        raise ValueError("No assessment exists for this domain. Run the assessment first.")
    if assessment.get("human_status") not in ("confirmed", "requires_examination"):
        raise ValueError(
            "Human verification is required before a notice can be drafted. "
            "Review the assessment and confirm the classification first."
        )
    enrichment = context["enrichment"] or {}
    reasons = load_json(assessment.get("reasons"), [])
    triggered = [r for r in reasons if r.get("triggered")]
    reference = _reference(domain)
    website_type = assessment.get("website_type") or "undetermined"
    justification = TEMPLATES.get(website_type, DEFAULT_TEMPLATE)

    ensure_dirs()
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    docx_path = DOCS_DIR / f"notice_{domain.replace('.', '_')}_{stamp}.docx"
    pdf_path = DOCS_DIR / f"notice_{domain.replace('.', '_')}_{stamp}.pdf"

    _write_docx(docx_path, domain, reference, assessment, enrichment, triggered, justification, context["complaints"])
    _write_pdf(pdf_path, domain, reference, assessment, enrichment, triggered, justification, context["complaints"])

    conn = connect()
    try:
        conn.execute(
            """INSERT INTO notices (domain, assessment_id, reference, docx_path, pdf_path, created_by, created_at)
               VALUES (?,?,?,?,?,?,?)""",
            (domain, assessment.get("id"), reference, str(docx_path), str(pdf_path), actor, now()),
        )
        conn.execute(
            "INSERT INTO audit_log (ts, actor, action, object_type, object_id, detail) VALUES (?,?,?,?,?,?)",
            (now(), actor, "notice_drafted", "domain", domain,
             f"{docx_path.name}; assessment #{assessment.get('id')}"),
        )
        conn.commit()
    finally:
        conn.close()
    return {"domain": domain, "reference": reference, "docx": str(docx_path), "pdf": str(pdf_path)}


def _lines(domain, reference, assessment, enrichment, triggered, justification, complaints) -> List[tuple]:
    """Shared content, rendered into both formats."""
    rows = [
        ("heading", "CYBER CRIME WING, TAMIL NADU POLICE"),
        ("subheading", "DRAFT COMMUNICATION - FOR REVIEW AND AUTHORISED SIGNATURE"),
        ("blank", ""),
        ("kv", ("Reference", reference)),
        ("kv", ("Date", datetime.now().strftime("%d %B %Y"))),
        ("kv", ("Domain", domain)),
        ("kv", ("Classification", TYPE_LABEL_TEXT.get(assessment.get("website_type") or "undetermined",
                                                      assessment.get("website_type") or "undetermined"))),
        ("kv", ("Risk level", f"{assessment.get('risk_level')} ({assessment.get('risk_pct')} percent red-flag score)")),
        ("blank", ""),
        ("para", "To: The Nodal Officer / Designated Officer, "
                 "the intermediary providing services in respect of the website named above."),
        ("blank", ""),
        ("para", "Subject: Request to remove or disable access to the website "
                 f"{domain} under Section 79(3)(b) of the Information Technology Act, 2000, "
                 "read with Rule 3(1)(d) of the Information Technology (Intermediary Guidelines "
                 "and Digital Media Ethics Code) Rules, 2021."),
        ("blank", ""),
        ("para", "1. The Cyber Crime Wing has received complaints in which the website "
                 f"{domain} has been used to defraud members of the public. The complaints are "
                 "listed at the end of this communication."),
        ("blank", ""),
        ("para", "2. " + justification),
        ("blank", ""),
        ("para", "3. The website was examined on the dates recorded in the evidence table below. "
                 "The capture was passive: no login was attempted, no form was submitted and no "
                 "payment was made."),
        ("blank", ""),
        ("kv", ("Final URL observed", enrichment.get("final_url") or "not reachable")),
        ("kv", ("HTTP status", str(enrichment.get("http_status") or "n/a"))),
        ("kv", ("Page title", enrichment.get("page_title") or "")),
        ("kv", ("Evidence captured at", enrichment.get("checked_at") or "")),
        ("kv", ("Evidence SHA-256", enrichment.get("snapshot_sha256") or "")),
        ("kv", ("Registrar", enrichment.get("rdap_registrar") or "not available")),
        ("kv", ("Hosting / IP", ", ".join(load_json(enrichment.get("resolved_ips"), []) or []) or "not available")),
        ("blank", ""),
        ("para", "4. The following red flags were recorded and verified by the reviewing officer:"),
        ("blank", ""),
    ]
    for item in triggered:
        rows.append(("bullet", f"{item.get('label')}: {item.get('reason')}"))
    rows += [
        ("blank", ""),
        ("para", "5. On the basis of the above, it is requested that access to the website "
                 f"{domain} be removed or disabled within the time provided under the Rules, and "
                 "that the action taken be communicated to this office."),
        ("blank", ""),
        ("para", "6. This communication is issued in the discharge of the statutory obligation "
                 "of the intermediary under Section 79(3)(b) of the Information Technology Act, 2000."),
        ("blank", ""),
        ("blank", ""),
        ("para", "For Cyber Crime Wing, Tamil Nadu Police"),
        ("para", "Authorised Signatory: ____________________"),
        ("blank", ""),
        ("subheading", "Annexure - complaints relied upon"),
    ]
    for complaint in complaints:
        rows.append(("bullet", f"{complaint.get('complaint_id')} | {complaint.get('received_date')} | "
                               f"{complaint.get('district')} | {complaint.get('category')}"))
    rows += [
        ("blank", ""),
        ("note", "This notice was drafted by PatrolLens from the evidence recorded in the case file. "
                 "It is a draft: it carries no legal effect until it is reviewed and signed by an "
                 "authorised officer."),
    ]
    return rows


def _write_docx(path: Path, domain, reference, assessment, enrichment, triggered, justification, complaints) -> None:
    from docx import Document
    from docx.shared import Pt

    document = Document()
    style = document.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    for kind, payload in _lines(domain, reference, assessment, enrichment, triggered, justification, complaints):
        if kind == "heading":
            document.add_heading(payload, level=1)
        elif kind == "subheading":
            document.add_heading(payload, level=2)
        elif kind == "para":
            document.add_paragraph(payload)
        elif kind == "bullet":
            document.add_paragraph(payload, style="List Bullet")
        elif kind == "kv":
            paragraph = document.add_paragraph()
            paragraph.add_run(payload[0] + ": ").bold = True
            paragraph.add_run(str(payload[1]))
        elif kind == "note":
            run = document.add_paragraph(payload).runs[0]
            run.italic = True
        else:
            document.add_paragraph("")
    document.save(str(path))


def _write_pdf(path: Path, domain, reference, assessment, enrichment, triggered, justification, complaints) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=10, leading=14)
    head = ParagraphStyle("head", parent=styles["Heading1"], fontSize=14, spaceAfter=6)
    sub = ParagraphStyle("sub", parent=styles["Heading2"], fontSize=11, spaceAfter=8)
    note = ParagraphStyle("note", parent=body, fontSize=8, textColor="#555555")

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm,
                            title=f"Draft 79(3)(b) notice - {domain}")
    flow = []
    for kind, payload in _lines(domain, reference, assessment, enrichment, triggered, justification, complaints):
        if kind == "heading":
            flow.append(Paragraph(payload, head))
        elif kind == "subheading":
            flow.append(Paragraph(payload, sub))
        elif kind == "para":
            flow.append(Paragraph(payload, body))
        elif kind == "bullet":
            flow.append(Paragraph("&bull; " + payload, body))
        elif kind == "kv":
            flow.append(Paragraph(f"<b>{payload[0]}:</b> {payload[1]}", body))
        elif kind == "note":
            flow.append(Paragraph(payload, note))
        else:
            flow.append(Spacer(1, 8))
    doc.build(flow)

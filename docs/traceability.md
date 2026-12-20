# Traceability: problem statement to implementation

Theme 2 — *Agentic AI for Cyber Patrolling & Digital Intelligence*.

Each row is a requirement from the Cyber Crime Wing's requirement document, what this build
does about it, and where to look. "Partial" means something real exists but does not cover
the whole requirement.

| § | Requirement | State | Where |
| --- | --- | --- | --- |
| B(a) | Ingest daily NCRP data in XLSX/CSV, analyse Crime Additional Information and suspect fields | Done | `backend/ingest.py`, `backend/pipeline.py` |
| B(b) | Extract websites, URLs, domains, social profiles, Instagram/Facebook/Telegram/WhatsApp identifiers, emails, phones, payment identifiers, other digital identifiers | Done for all listed kinds; keyword patterns + offsets | `backend/extract.py` |
| B(b) | Use a combination of keyword patterns, NLP and local LLM extraction | Rules and patterns are the core. An Ollama adapter exists but is **disabled by default** and is not required by any result in this build | `backend/llm.py`, `backend/config/scoring.yaml` |
| B(c) | Correlate against the existing local database: repeated domains, URLs, handles, similar domains, TLD variations, typographical variations, previously fraudulent/blacklisted/blocked domains, repeated payment identifiers | Done | `backend/correlate.py`, `backend/extract.py` (`lookalikes`, `label_similarity`) |
| B(c) | Show whether a domain is New / Previously Reported / Blacklisted / Under Monitoring / Previously Actioned / Whitelisted | Done | `backend/correlate.py` (`STATUS_LABELS`) |
| B(d) | Open the page, capture a screenshot, record actual and final URL, date/time, status, redirections, SHA-256 of the screenshot, store it, extract visible text, identify forms, login, payment, contact and suspicious claims | Done. Screenshot needs Chrome/Chromium or Playwright on the machine and says so when absent; the page snapshot and its SHA-256 are always stored | `backend/enrich.py` |
| B(d) | Record failed attempts: unavailable, login required, private, suspended, access denied, CAPTCHA/bot protection, geo-blocked, timeout, expired domain, DNS failure | Done for DNS failure, connection refused, timeout, TLS error, HTTP error, bot protection / CAPTCHA and generic connection errors. Login-required, suspended, geo-blocked and expired-domain are recognised only through the HTTP status and page text | `backend/enrich.py` |
| B(d) | Never transact or submit personal information during analysis | Enforced by design: capture is GET-only, forms are never submitted | `backend/enrich.py` |
| B(e) | Collect domain intelligence: registrar, registration details, creation/expiry, status, abuse contact, DNS, nameservers, MX, resolved IP, hosting organisation, ASN, CDN/proxy, TLS certificate details | Registrar, dates, status, abuse email, NS, MX, IP, TLS are read from RDAP and public DNS. ASN and hosting organisation come from RDAP for the IP where available. CDN/proxy attribution and historical DNS are **not** built | `backend/enrich.py` (`_rdap`, `_dns`, `_tls`) |
| B(f) | Blacklist identification with source, date, reason, confidence, previous complaints, previous action, related domains; distinguish confirmed / reported / suspected / not found / unknown | Register matching with source, date, reason and confidence. Two public feeds (OpenPhish, Phishing Army) import on demand; a CSV importer seeds the register. URLhaus needs an API key and is not wired. The confirmed/reported/suspected distinction is carried by status, not by a separate confidence scale | `backend/feeds.py`, `backend/correlate.py` |
| B(g) | Identify payment modes: UPI, UPI QR, bank transfer, IMPS/NEFT/RTGS, cards, net banking, gateways, wallets, crypto, gift cards, payment links, QR, international | Done for the modes that appear in text or page structure | `backend/payments.py` (`detect_payment_modes`) |
| B(g) | Identify the 15 payment red flags | All 15 implemented as named rules with written reasons | `backend/payments.py` (`evaluate_payment_flags`) |
| B(h) | Payment risk score: mode, gateway, gateway domain, beneficiary visibility, anonymous/suspicious indicators, unauthorised gateway indicator, red flag count, percentage, AI explanation, human verification | Done. "AI explanation" is the written reason attached to each flag | `backend/payments.py`, `backend/pipeline.py` |
| B(i) | Website red flags across domain, content, payment and correlation groups | Done, 18 website rules + the 15 payment rules | `backend/risk.py` |
| B(j) | Overall risk score / red-flag percentage with configurable methodology, and separate display of flags, criteria, weighted score, percentage, level and reasons | Done, with group weights and escalation floors in `scoring.yaml` | `backend/risk.py`, `backend/config/scoring.yaml` |
| B(k) | Classify website / fraud type from complaint narrative, URL, content, keywords, structure, payment, domain age, infrastructure, blacklist, similarity, history | Done by rule scoring over page text, complaint narrative and payment signals | `backend/risk.py` (`classify`) |
| B(l) | Human verification: accept, reject, modify, choose another category, mark requires examination or benign, add remarks, record evidence, confirm flags | All four decisions plus re-categorisation are recorded with reviewer, time, remarks and the chosen category in the audit log | `backend/api.py` (`/review`), `frontend/src/components/DomainDetail.jsx` |
| B(m) | Infrastructure correlation: related domains on shared hosting, shared nameservers, shared certificates, redirects | Clustering by public IP, nameserver set, certificate fingerprint and DNS provider, plus register relations, look-alike generation and redirects. Clustering by issuer is deliberately not used - one issuer groups most of the internet. ASN-level clustering is **not** built | `backend/infrastructure.py`, `backend/correlate.py` |
| B(n) | Preserve payment and website evidence: URL, final URL, screenshot, timestamp, title, text, payment mode, gateway, UPI, QR, metadata, source reference | Done except raw HTML metadata fields (stored as page snapshots) | `backend/enrich.py`, `data/evidence/` |
| B(o) | Generate draft Section 79(3)(b) notices with justification templates, DOCX and PDF, using the human-verified classification | Done, with per-category justification text and a hard block until a human confirms | `backend/notices.py` |
| B(p) | Periodic monitoring of IP, DNS, hosting, registrar, SSL, content, gateway, payment identifier, related domains, blacklist status and availability, with alerts and CSV/XLSX export | IP, registrar, certificate, content hash, availability and payment identifiers are diffed and alerted. DNS/NS, hosting organisation, blacklist status and related-domain changes are not diffed yet. Trigger is manual or an external scheduler; no built-in cron | `backend/monitor.py` |
| C | Consolidated record with the listed fields, exportable | Done as CSV and XLSX, and as the domain view | `backend/api.py` |
| 1.1–1.4 (users, roles, backend enforcement, hashed passwords) | Taken from the requirement document's user model: two roles, enforced on the server, hashed passwords, session expiry | Done | `backend/auth.py`, `backend/api.py` |
| D | Fully local, local model, explainability, evidence preservation, human in the loop, configurable intelligence sources and thresholds, passive analysis, no real credentials, AI output as decision support | Local, no cloud calls; every score has written reasons; weights and floors are configurable; passive capture only; human confirmation gates enforcement | throughout |

## Known gaps, stated plainly

1. URLhaus is not wired (it requires an API key); OpenPhish and Phishing Army are.
2. The local model adapter is present but off; results in this build never depend on it.
3. Password hashing uses PBKDF2-SHA256 from the standard library rather than bcrypt, to avoid
   a compiled dependency on a district laptop. The requirement document names bcrypt; the
   properties that matter (salted, slow, one-way) are the same.
4. No OCR. The interface is bilingual (English and Tamil) for navigation, headings, enums and
   field labels; recorded evidence - page titles, complaint narratives, snippets - stays in the
   language it was recorded in, because translating it would misrepresent the record.
5. Screenshots depend on a headless browser being installed on the workstation.
6. Monitoring has no internal scheduler.
7. Classification is rule based; it is not trained on the Wing's own data.

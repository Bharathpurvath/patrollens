# PatrolLens

An agentic AI console for **cyber patrolling and digital intelligence**, built for the
TN Police Hackathon 2026 (Cyber Crime Wing, Tamil Nadu Police), problem statement theme 2.

PatrolLens takes a day's NCRP complaint export, pulls the websites, handles, phone
numbers, UPI IDs and wallets out of the free text, checks them against the Wing's own
records and look-alike variants, visits the sites passively to capture evidence, works out
how they take money, scores the risk with a rule set the Wing can edit, and — only after
an officer confirms the finding — drafts a Section 79(3)(b) blocking notice.

Everything runs on one computer. There is no cloud service, no paid API and no external
model call in the default configuration.

![Patrolling queue](docs/screenshots/queue.png)

## Status: what this build actually does

This is a working prototype, not a finished product. The table below is the honest
version; the same list is in `docs/traceability.md` mapped to the problem statement.

| Area | State |
| --- | --- |
| XLSX / CSV complaint intake with header detection and column aliasing | **Working** |
| Unreadable rows reported with a reason instead of being dropped | **Working** |
| Indicator extraction (URL, domain, Instagram, Facebook, Telegram, WhatsApp, email, phone, UPI, crypto, payment links, gift cards) with character offsets | **Working** |
| Correlation with a local intelligence register (blacklist, reported, watchlist, actioned, whitelist) | **Working** |
| Look-alike detection: typo-squat, TLD swap, homoglyph, transposition, brand-inside-label | **Working** |
| Passive capture: HTTP status, redirect chain, final URL, page title, page snapshots with SHA-256, screenshot | **Working** |
| Follows the site's own payment / application link one step further | **Working** (up to 3 same-site pages) |
| Domain intelligence: RDAP registrar and dates, DNS A/NS/MX, hosting IP, TLS issuer and validity | **Working** (public sources only; failures recorded, not guessed) |
| Payment mode detection and the 15 payment red flags from the problem statement | **Working** |
| Website red flags in four groups, weighted, configurable, with a written reason per flag | **Working** |
| Website type classification with confidence | **Working** (rule based) |
| Human verification with reviewer, time and remarks | **Working** |
| Draft Section 79(3)(b) notice in DOCX and PDF, refused until a human confirms | **Working** |
| Monitoring re-capture with change alerts (IP, certificate, content hash, availability, payment identifiers) | **Working**, triggered by the officer or a scheduled task; there is no built-in cron |
| Consolidated record export | **Working** (CSV from the queue, XLSX from `/api/export/records.xlsx`) |
| Append-only audit log | **Working** |
| Local LLM extraction | **Adapter written, disabled by default.** If Ollama is running on the same machine it can be switched on in `scoring.yaml`; the deterministic extractor carries every result in this build |
| Blacklist and threat-intelligence feeds | **Working for two public feeds**: OpenPhish and the Phishing Army blocklist, imported on demand with source, date and confidence recorded against every domain. URLhaus is not wired: it moved bulk exports behind an API key in October 2026 |
| OCR of scanned documents | **Not built** (not required by this theme) |
| Reviewer re-categorisation | **Working.** The reviewer can override the AI website type; the original stays in the assessment and the override is audited |
| Shared-infrastructure clustering | **Working.** Groups captured domains by public IP, exact nameserver set, certificate fingerprint (not issuer: everyone shares an issuer) and DNS provider as a weak signal. The **Infrastructure** tab captures a reference set of three real IANA domains so the mechanism can be shown on real data; in the offline demo the replicas resolve to loopback and are deliberately excluded |
| Authentication and roles | **Working.** Two roles as the requirement document sets them: an Investigating Officer does the case work, an Administrator manages accounts and reads the audit log, and neither can do the other's job. Passwords are PBKDF2-SHA256 hashed, sessions are HttpOnly cookies with an 8-hour expiry, and every login, failed attempt and account change is audited |
| Tamil interface | **Not built.** English only |
| Screenshot capture | **Working where Chrome or Chromium is installed**; the record says so when it is not |

Nothing in this repository claims a capability that is not in the table.

## Run it

Requirements: Python 3.10+.

```bash
pip install -r requirements.txt
python -m backend.api
```

On first run the application creates an `admin` (Administrator) and an `officer`
(Investigating Officer) account and writes their generated passwords once to
`data/initial_credentials.txt` on that machine. Sign in, then press **Load sample dataset**.

Open <http://127.0.0.1:8000> and press **Load sample dataset**. That seeds the
intelligence register, ingests the synthetic complaint file and captures and scores every
website in it.

For the offline demo, start the replica sites first (in a second terminal):

```bash
python tools/serve_mock_sites.py
```

The three suspect domains in the sample data point at these local replicas through
`enrichment.demo_hosts` in `backend/config/scoring.yaml`. Remove that block to capture the
real domains instead. Every record captured through an override is marked
`capture_mode: demo_replica` in the UI, so a replica can never be mistaken for a live site.

Infrastructure: the **Infrastructure** tab has a **Capture reference set** button. It captures
example.com, example.net and example.org (IANA-reserved documentation domains) for correlation
only: they are never scored as suspects and never enter the queue. It needs internet; without
it the tab shows no clusters.

Threat feeds: the **Monitoring** tab has a **Refresh threat feeds** button. It pulls the
OpenPhish feed and the Phishing Army blocklist, keeps the domains, and records the source,
date and confidence against each one. Feed domains are never visited. A fresh install has an
empty feed register until you press it once, and the application works fine without it.

Ingesting your own file: use the **Ingest complaint file** button. The parser looks for a
header row in the first 15 rows and accepts common NCRP column names
(`Complaint ID`, `Crime Additional Information`, `Suspect Mobile`, and so on). If it cannot
find the description column it says which columns it did find instead of importing nothing
silently.

Front-end development:

```bash
cd frontend
npm install
npm run dev        # http://127.0.0.1:5173, proxies /api to port 8000
```

`frontend/dist` is committed so the packaged build runs without Node.

Tests:

```bash
python -m unittest discover -s tests -v
```

## How the scoring works

Every red flag is a named rule with a weight in `backend/config/scoring.yaml` and a written
reason. Weights are relative; only their ratios matter.

- **Four groups** — domain and infrastructure, website content, payment, intelligence
  correlation — each produce a percentage of the weight that fired against the weight that
  could be evaluated. The overall score is their weighted average.
- **Not evaluated is not clean.** If no certificate could be read, or the page was offline,
  that flag is excluded from its group's denominator instead of counting as a pass.
- **Floors.** A weighted average alone lets a blacklisted domain read as "low" because its
  page happened to be offline. Six decisive signals therefore raise the score to a minimum:
  blacklist match, previous blocking action, look-alike domain that collects credentials,
  shared payment identifier, repeated complaints, and a complaint naming a payment
  identifier. Each floor that applies is listed in the UI and in the notice.
- **Payment score** is the weighted share of the fifteen payment red flags that fired.

An officer can change any weight at runtime through `PUT /api/config` or by editing the
YAML. Nothing in the score is a conclusion of guilt: the action is a recommendation, and
the notice cannot be drafted until a human confirms the classification.

## Data and safety

- The dataset in `sample_data/` is **synthetic**. Names, phone numbers, accounts and domains
  are invented, and the pages served by `tools/serve_mock_sites.py` are fictional.
- Capture is passive: no login, no form submission, no credential entry, no payment.
- A bot wall, login wall or dead host is **recorded as a failure reason**, never worked
  around.
- Evidence files and the database stay in `data/`, which is git-ignored.

## Layout

```
backend/          Python service (FastAPI + SQLite)
  api.py          HTTP routes
  ingest.py       complaint file parsing and column mapping
  extract.py      indicator extraction and look-alike generation
  correlate.py    intelligence register matching and cross-case links
  enrich.py       passive capture: HTTP, RDAP, DNS, TLS, screenshots
  payments.py     payment detection and the 15 payment red flags
  risk.py         website red flags, group scoring, classification
  notices.py      draft 79(3)(b) notice (DOCX + PDF)
  monitor.py      re-capture and change detection
  pipeline.py     orchestration and storage
  llm.py          optional local model adapter (disabled by default)
  config/scoring.yaml
frontend/         React + Vite console
sample_data/      synthetic complaint file, intelligence seed, replica sites
tools/            sample data generator, replica site server
docs/             architecture, traceability, demo script, abstract
tests/            unit tests for the deterministic parts
```

## Licence and use

Written for a hackathon submission. The scoring rules are a starting point for discussion
with the Cyber Crime Wing, not a validated risk model.

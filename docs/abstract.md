# PatrolLens — An Agentic AI Console for Cyber Patrolling and Digital Intelligence

**Theme:** Agentic AI for Cyber Patrolling & Digital Intelligence
**TN Police Hackathon 2026, Cyber Crime Wing, Tamil Nadu Police**
**Team:** Bharath B (solo entry, professional — software developer; Python, SQL, React), Chennai

## The problem

Every day the Cyber Crime Wing receives complaints through the NCRP portal. The useful part
sits in free text: a complainant describes a website, an Instagram handle, a Telegram
channel, a UPI ID. A patrolling officer has to read each complaint, pull the indicators out by
hand, check whether the domain has been seen before, find out who registered it, visit the
site, capture it, work out how it takes money, and then write a report or a blocking notice.
It is repetitive, it does not scale with complaint volume, and the same infrastructure often
comes back under a new case number without anyone noticing the link.

## What we propose

PatrolLens is a locally deployable web application that turns a day's complaint file into
reviewed, evidence-linked intelligence on websites and payment infrastructure. The officer
drops in the daily NCRP export as XLSX or CSV. A chain of agents then works the file:

- **Intake agent** reads the Crime Additional Information and suspect-detail fields, maps
  columns across differing export layouts, and flags rows it cannot read instead of dropping
  them silently.
- **Extraction agent** pulls websites, URLs, domains, Instagram, Facebook, Telegram and
  WhatsApp handles, email addresses, phone numbers, UPI IDs, payment links and wallet
  addresses, keeping character offsets so every indicator links back to the exact sentence it
  came from.
- **Correlation agent** matches each indicator against the Wing's own history — previously
  reported domains, repeated handles, repeated payment identifiers — and against look-alike
  variants such as typo-squats, homoglyphs and TLD swaps, so a new domain impersonating one
  already reported is surfaced as related rather than as new.
- **Enrichment agent** visits each site passively: HTTP status, redirect chain, final URL,
  page title, visible text, a stored page snapshot with its SHA-256 and a rendered screenshot,
  plus RDAP registration data, DNS, hosting IP and TLS certificate details. Failed visits are
  recorded with the reason — DNS failure, timeout, login wall, bot protection — which is
  itself intelligence.
- **Payment agent** reads what the site publicly says about how it takes money (UPI IDs and
  QR codes, personal bank accounts, gateways, crypto) and applies fifteen configurable
  payment red flags. A UPI ID on a "company" site that resolves to an individual, a gateway
  sitting on a different domain, crypto-only payment: each is a weighted contribution with a
  written reason, not a verdict.
- **Risk agent** combines domain, content, payment and correlation flags into a red-flag
  percentage and a Low, Medium, High or Critical level, with every weight visible and editable
  by the Wing.

Nothing leaves the laptop. Every score is decision support: an officer accepts, rejects,
reclassifies or marks "requires further examination", and the name, time and remarks go into
an append-only audit log. Only after a human confirms does the system draft the Section
79(3)(b) notice from the verified record and its evidence, as DOCX or PDF. A monitoring job
re-checks actioned domains and raises an alert when the IP, certificate, content hash or
payment identifier changes.

## Why this is buildable and demonstrable

The prototype is a working pipeline on synthetic complaint data: React front end, Python
service, SQL database, no cloud dependency and no paid API. The model layer is optional and
local (a small model served by Ollama); the deterministic extractor and rules engine carry the
demo, so the system still works with the model switched off and every output can be traced to
a rule or a source record. Nothing in the demo touches real complaints, real suspects or real
personal data.

## Deliverables

Source code with installation notes, the working application, sample dataset and expected
outputs, the configurable scoring workbook, a sample investigation report and a drafted
79(3)(b) notice, and a written list of what is built versus planned.

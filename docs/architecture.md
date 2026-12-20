# Architecture

```
NCRP export (XLSX / CSV)
        │
        ▼
  ┌───────────────┐     ┌──────────────────────┐
  │ Intake agent  │────▶│ complaints, indicators│
  │ ingest.py     │     │        (SQLite)       │
  └───────────────┘     └──────────┬───────────┘
        │                          │
        ▼                          ▼
  ┌───────────────┐     ┌──────────────────────┐
  │ Extraction    │     │ Correlation agent    │◀── intelligence register
  │ extract.py    │     │ correlate.py         │    (blacklist, reported,
  └───────┬───────┘     └──────────┬───────────┘     watchlist, actioned,
          │                        │                 whitelist)
          ▼                        ▼
  ┌───────────────┐     ┌──────────────────────┐
  │ Capture agent │     │ Look-alike engine    │
  │ enrich.py     │     │ typo/TLD/homoglyph   │
  └───────┬───────┘     └──────────┬───────────┘
          │   page snapshots,      │
          │   SHA-256, screenshots │
          ▼                        ▼
  ┌───────────────┐     ┌──────────────────────┐
  │ Payment agent │────▶│ Risk agent           │
  │ payments.py   │     │ risk.py              │
  └───────────────┘     └──────────┬───────────┘
                                   │
                     ┌─────────────┴─────────────┐
                     ▼                           ▼
            ┌─────────────────┐        ┌──────────────────┐
            │ Human review    │───────▶│ Notice drafting  │
            │ api.py /review  │        │ notices.py       │
            └─────────────────┘        └──────────────────┘
                     │
                     ▼
            ┌─────────────────┐
            │ Monitoring      │
            │ monitor.py      │
            └─────────────────┘
```

## Why it is built this way

**One process, one file, no services.** The application is a Python process and a SQLite
file, plus static front-end assets. A patrolling workstation in a district office should not
need a database administrator, a container runtime or internet access to run it.

**Rules first, model second.** Every finding in this build can be traced to a named rule and
a source record. That is a deliberate choice for a police workflow: an officer has to be able
to defend a blocking notice, and "the model said so" is not a defence. The local model
adapter exists for the extraction and summarisation steps where a model genuinely helps, and
the system is designed to keep working when it is absent.

**Evidence before judgement.** The capture step stores the bytes it received and their hash
before any scoring happens. Re-capturing the same domain appends a new record instead of
overwriting the old one, so the history of what a site looked like on each date survives.

**Not evaluated is not clean.** A flag with no data behind it is excluded from its group
rather than counted as a pass. This is what keeps a domain that was offline at capture time
from reading as "low risk", together with the escalation floors.

**Human confirmation is a gate, not a checkbox.** The notice builder refuses to run until an
assessment has been confirmed or marked for further examination, and the reviewer's name,
time and remarks are appended to the audit log.

## Data model

| Table | Holds |
| --- | --- |
| `complaints` | One row per complaint, including the free-text description and suspect fields |
| `indicators` | Every extracted identifier with its character offsets and the sentence it came from |
| `intel_domains` | The Wing's own register: status, source, reason, first and last seen |
| `enrichments` | One row per capture: URLs, status, redirect chain, snapshot hash, screenshot, text, DNS, RDAP, TLS, failure reason, per-page list |
| `payment_findings` | Payment routes and identifiers found on the last capture |
| `assessments` | One row per scoring run: flags, reasons, group scores, levels, action, human status |
| `alerts` | Changes detected by monitoring |
| `notices` | Drafted notices and their files |
| `audit_log` | Append-only record of every action, with actor and detail |

## Request flow for one complaint file

1. `POST /api/ingest` parses the file, maps the columns, upserts complaints, extracts
   indicators from the description and from the suspect fields, and returns a summary that
   includes every skipped row with its reason.
2. The UI then calls `POST /api/domains/{domain}/assess` for each domain found. Each call
   captures the site, stores the evidence, correlates it, scores it and stores an assessment.
3. The officer opens a domain, reads the flags and their reasons, and records a review.
4. A confirmed domain can produce a draft notice.
5. `POST /api/monitor/run` re-captures the domains that matter and raises alerts for what
   changed.

## Security posture

- The service binds to `127.0.0.1` only.
- Capture never authenticates, never submits a form, never pays and never tries to defeat a
  bot check.
- Evidence and database files live under `data/`, which is git-ignored.
- No request leaves the machine except the passive capture of the domain being examined and
  the public registry and DNS lookups needed to describe it.

## What a production build would add

- Authentication, roles (investigating officer, administrator) and per-officer sessions.
- Live threat-intelligence and blacklist feed connectors with source confidence.
- Shared-hosting and certificate clustering for infrastructure correlation.
- A scheduler for monitoring, with per-domain intervals.
- Tamil interface strings and Tamil notice templates.
- Packaging as a signed desktop installer with the local model bundled.

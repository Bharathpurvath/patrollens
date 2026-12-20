# Five-week build plan (21 December 2026 to 29 January 2027)

The abstract was written on 20 December. The hackathon is on 29 January 2027. This is how
the prototype becomes a submission that survives a jury question.

## Week 1 (22–28 Dec) — the pipeline the jury sees first

- [x] Intake, extraction, correlation, capture, payment flags, scoring, review, notice,
      monitoring: all working on the synthetic dataset before the abstract deadline
- [ ] Add the 30-complaint synthetic set that exercises every one of the fifteen payment
      flags at least once
- [ ] Freeze the scoring workbook: one sheet per flag, weight, and what evidence fires it
- [ ] Record the two-minute walkthrough

## Week 2 (29 Dec – 4 Jan) — depth on capture

- [ ] Certificate and registrar change history per domain (needs a second capture on a
      different date; the diff code already exists)
- [ ] Recognise login walls, suspended accounts and geo-blocks from page text, not just
      status codes
- [ ] DNS and hosting-organisation diffing in the monitor
- [ ] XLSX export alongside CSV

## Week 3 (5–11 Jan) — intelligence and classification

- [ ] A blacklist feed connector (a public feed plus a CSV importer) with source and
      confidence columns
- [ ] Shared-hosting clustering: group domains by IP and certificate
- [ ] Improve classification with a labelled set of the sample complaints and report
      precision per category honestly
- [ ] Optional local model: enable it for extraction only, and measure how many extra
      indicators it finds against the rule engine on the same data

## Week 4 (12–18 Jan) — the officer's side

- [ ] Authentication with two roles, so the audit log has a real identity
- [ ] Tamil labels for the main actions and Tamil notice template
- [ ] Reviewer re-categorisation (choose another website type), with the original
      AI classification kept alongside
- [ ] Monitoring scheduler with per-domain intervals

## Week 5 (19–28 Jan) — proof and polish

- [ ] Packaging: a single installer or a documented offline setup for a Windows workstation
- [ ] Model card / system card: what it does, what it does not, where it fails
- [ ] Final demo data, screenshots and the five-minute presentation
- [ ] Rehearse the demo offline, with the network cable out

## What must be true on 29 January

1. The application runs on a laptop with no internet and no paid API.
2. A complaint file goes in and a scored, evidence-linked queue comes out.
3. Every number on screen can be traced to a rule and a source record.
4. A notice is produced only after a human confirms.
5. The known-gaps list is on screen, not hidden in a slide.

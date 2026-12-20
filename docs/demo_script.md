# Five-minute demo script

Everything below runs offline on one laptop.

**Setup before the room fills**

```bash
python tools/serve_mock_sites.py     # terminal 1: the three replica sites
python -m backend.api                # terminal 2: the console
```

Open <http://127.0.0.1:8000>. Delete `data/patrollens.db` first if you want a clean start.

Every count and score below was checked against a fresh database on 20 December 2026 - it is
what the console actually printed, not what it was meant to print. If a number on screen differs
on the day, read it out as it is; the script is a rehearsal, not a claim.

---

**0:00 — the problem, in one line**

"Every complaint has a website, a handle or a UPI ID buried in a paragraph. Today an officer
reads each one by hand. This console does the reading, the visiting and the arithmetic, and
leaves the decision to the officer."

**0:20 — intake**

Press **Load sample dataset**. Point at the banner: *15 rows read, 14 imported, 1 row skipped
because the description was empty.* "It tells you what it could not read instead of losing it
quietly."

**0:50 — the queue**

The queue is sorted by risk. Two are High, five Medium, one Low, and two whitelisted that read
zero because the Wing has already verified them. Fourteen complaints, sixty-two indicators, ten
websites, eight waiting for a reviewer.

**1:20 — open `kavipay-secure-login.in`**

Read the pills: High, 75 percent, phishing, intelligence says Under Monitoring, review says
pending.

Then the risk composition: domain 47.6, content 57.9, payment 55.1, intelligence 55.2. "Each
group is a share of the weight that fired against the weight that could be evaluated. A flag
with no data behind it is excluded, not counted as a pass."

Scroll the red flags. Every line has a reason: look-alike of `kavipay.in`, unsupported RBI
claim, card fields on the page, three complaints already on record, the same UPI identifier as
three other cases.

Point at the minimum-score note: "a look-alike domain that collects credentials cannot score
below High, however quiet the rest of the page is. The floors are in the config file, not in
the code."

**2:20 — the evidence**

The evidence panel shows the final URL, the status, the page title, the capture time and the
SHA-256 of the stored snapshot. Click **View captured screenshot**. Two pages were visited:
the landing page and the payment page the site linked to.

Payment intelligence: UPI `kavipay.help@okhdfcbank`, also present in three other complaints, and
card fields on the payment page. Two flags fired on this: the shared payment identifier, and the
payment floor it triggers. "No payment was made — this was read off the page."

**3:00 — the human gate**

Type a remark, press **Confirm classification**. The pill changes to confirmed.

Now press **Draft 79(3)(b) notice**. Open the PDF. "It carries the reference, the
classification, the evidence hash and the flags the officer confirmed. Before I confirmed it,
this button was disabled — try it on any other row."

**4:00 — monitoring**

Go to **Monitoring** and press **Run monitoring check now**. Nothing changes, because the
replica sites have not changed. "Change the page and it reports IP, certificate, content hash,
availability or payment identifier movement."

**4:10 — infrastructure**

Open the **Infrastructure** tab and press **Capture reference set**. Three real IANA domains are
captured and grouped: same DNS provider, and the tab says plainly that this is a weak signal. "On
suspect domains the same view groups them by shared IP or by the same certificate, which is how
one operation gets caught running five storefronts."

**4:20 — the honest part**

Open `docs/traceability.md`. "This maps every requirement in the Wing's document to what is
built and what is not. Built: two roles enforced on the server, two public threat feeds that
import on demand, infrastructure clustering by IP, nameservers, certificate fingerprint and DNS
provider, and a bilingual English and Tamil interface. Not built: the URLhaus feed, which needs an
API key; ASN-level clustering; OCR; a built-in scheduler; and any trained model - the scoring is
rules, and it is a starting point for the Wing to tune, not a validated model."

**4:45 — close**

"Five weeks took it from an empty folder to a working pipeline on synthetic data. The next
five are in `docs/plan.md`: the URLhaus feed, ASN clustering, OCR on captured screenshots, a
built-in scheduler, and an installer that runs on a district office laptop with the network cable
out."

---

## Questions the jury will ask

**"Is this just a chatbot?"** No. The model is optional; every result in the demo comes from a
named rule and a stored record. A chatbot cannot produce a hash-linked evidence file or an
audit trail.

**"What if the site is down?"** Then the failure is recorded with its reason and the score
rests on the domain, the payment identifiers and the complaint history. The content group is
excluded rather than scored as clean.

**"How do you stop a wrong block?"** The notice cannot be drafted until an officer confirms,
the reviewer is named, and every flag carries a written reason that the notice reproduces.

**"Is any of this real data?"** No. The complaints, names, numbers, accounts and websites are
synthetic, and the suspect pages are served from `tools/serve_mock_sites.py` on localhost.

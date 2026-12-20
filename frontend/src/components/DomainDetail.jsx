import React, { useCallback, useEffect, useState } from 'react'
import { get, post } from '../api.js'

const LEVEL_CLASS = {
  Critical: 'pill critical',
  High: 'pill high',
  Medium: 'pill medium',
  Low: 'pill low'
}

const MODE_LABELS = {
  upi: 'UPI',
  upi_qr: 'UPI QR code',
  beneficiary_name: 'Beneficiary name',
  personal_account: 'Personal account',
  bank_transfer: 'Bank transfer',
  card: 'Card',
  net_banking: 'Net banking',
  wallet: 'Wallet',
  payment_gateway: 'Payment gateway',
  embedded_frame: 'Embedded payment frame',
  crypto: 'Crypto',
  gift_card: 'Gift card',
  payment_link: 'Payment link',
  international: 'International transfer'
}

const TYPE_OPTIONS = {
  phishing: 'Phishing website',
  fake_investment: 'Fake investment / trading',
  fake_loan: 'Fake loan website',
  fake_job: 'Fake job / recruitment',
  fake_ecommerce: 'Fake e-commerce',
  fake_customer_care: 'Fake customer care',
  fake_utility: 'Fake utility / government',
  crypto_scam: 'Cryptocurrency scam',
  undetermined: 'Suspicious, category undetermined',
  benign: 'Benign / legitimate'
}

const REVIEW_OPTIONS = [
  ['confirmed', 'Confirm classification'],
  ['requires_examination', 'Requires further examination'],
  ['rejected', 'Reject classification'],
  ['benign', 'Mark benign / false positive']
]

export default function DomainDetail({ domain, onBack, onChanged }) {
  const [record, setRecord] = useState(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState('')
  const [remarks, setRemarks] = useState('')
  const [reclassify, setReclassify] = useState('')

  const load = useCallback(() => {
    get(`/api/domains/${encodeURIComponent(domain)}`)
      .then((data) => {
        setRecord(data)
        setRemarks((data.assessment && data.assessment.remarks) || '')
      })
      .catch((e) => setError(e.message))
  }, [domain])

  useEffect(() => {
    load()
  }, [load])

  async function capture() {
    setBusy('capture')
    setError('')
    try {
      await post(`/api/domains/${encodeURIComponent(domain)}/assess`, { capture: true })
      load()
      onChanged && onChanged()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  async function review(status) {
    setBusy('review')
    setError('')
    setMessage('')
    try {
      await post(`/api/domains/${encodeURIComponent(domain)}/review`, {
        status,
        remarks,
        website_type: reclassify || null
      })
      setMessage(`Review recorded: ${status.replace('_', ' ')}.`)
      load()
      onChanged && onChanged()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  async function draftNotice() {
    setBusy('notice')
    setError('')
    setMessage('')
    try {
      const result = await post(`/api/domains/${encodeURIComponent(domain)}/notice`)
      setMessage(`Draft notice ${result.reference} created.`)
      setRecord((current) => ({ ...current, notices: [{ ...result, created_at: 'just now' }, ...(current.notices || [])] }))
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  if (!record) {
    return (
      <section>
        <button className="ghost" onClick={onBack}>
          ← Back to queue
        </button>
        {error ? <div className="banner error">{error}</div> : <p className="muted">Loading…</p>}
      </section>
    )
  }

  const assessment = record.assessment || {}
  const enrichment = record.enrichment || {}
  const reasons = assessment.reasons || []
  const triggered = reasons.filter((item) => item.triggered && !String(item.flag).startsWith('floor_'))
  const floors = reasons.filter((item) => String(item.flag).startsWith('floor_'))
  const clean = reasons.filter((item) => !item.triggered)
  const groups = assessment.group_scores || {}
  const canDraft = assessment.human_status === 'confirmed' || assessment.human_status === 'requires_examination'

  return (
    <section>
      <button className="ghost" onClick={onBack}>
        ← Back to queue
      </button>

      <div className="detail-head">
        <div>
          <h2 className="mono">{record.domain}</h2>
          <div className="pills">
            {assessment.risk_level ? (
              <span className={LEVEL_CLASS[assessment.risk_level] || 'pill'}>{assessment.risk_level}</span>
            ) : null}
            {assessment.risk_pct !== undefined ? <span className="pill">{assessment.risk_pct}% red flags</span> : null}
            {assessment.website_type_label ? <span className="pill">{assessment.website_type_label}</span> : null}
            <span className="pill">
              intelligence: {(record.correlation && record.correlation.status_label) || 'New'}
            </span>
            <span className="pill">review: {assessment.human_status || 'pending'}</span>
            {enrichment.capture_mode === 'demo_replica' ? <span className="pill warn">demo replica capture</span> : null}
          </div>
        </div>
        <div className="detail-actions">
          <button className="ghost" onClick={capture} disabled={busy === 'capture'}>
            {busy === 'capture' ? 'Capturing…' : 'Re-capture evidence'}
          </button>
          <button className="primary" onClick={draftNotice} disabled={!canDraft || busy === 'notice'}>
            Draft 79(3)(b) notice
          </button>
        </div>
      </div>

      {message ? <div className="banner ok">{message}</div> : null}
      {error ? <div className="banner error">{error}</div> : null}

      <div className="columns">
        <div className="card">
          <h3>Risk composition</h3>
          {['domain', 'content', 'payment', 'intelligence'].map((group) => (
            <div key={group} className="bar-row">
              <span>{group}</span>
              <div className="bar">
                <div
                  className="bar-fill"
                  style={{ width: `${groups[group] === null || groups[group] === undefined ? 0 : groups[group]}%` }}
                />
              </div>
              <span className="mono">
                {groups[group] === null || groups[group] === undefined ? 'not evaluated' : `${groups[group]}%`}
              </span>
            </div>
          ))}
          <p className="muted small">
            {assessment.red_flag_count} red flags out of {assessment.applicable_criteria} criteria that could be
            evaluated. {assessment.ai_confidence ? `Classification confidence ${assessment.ai_confidence}.` : ''}
          </p>
          <h3>Recommended action</h3>
          <p>{assessment.action_recommended || 'not assessed'}</p>
        </div>

        <div className="card">
          <h3>Evidence captured</h3>
          <dl className="facts">
            <dt>Final URL</dt>
            <dd className="mono">{enrichment.final_url || 'not reachable'}</dd>
            <dt>HTTP status</dt>
            <dd>{enrichment.http_status || 'n/a'}</dd>
            <dt>Page title</dt>
            <dd>{enrichment.page_title || '—'}</dd>
            <dt>Captured at</dt>
            <dd>{enrichment.checked_at || '—'}</dd>
            <dt>Snapshot SHA-256</dt>
            <dd className="mono small">{enrichment.snapshot_sha256 || 'no snapshot'}</dd>
            <dt>Registrar</dt>
            <dd>{enrichment.rdap_registrar || 'not available'}</dd>
            <dt>Registered</dt>
            <dd>{enrichment.rdap_created || 'not available'}</dd>
            <dt>Hosting IP</dt>
            <dd className="mono">{(enrichment.resolved_ips || []).join(', ') || 'not resolved'}</dd>
            <dt>Certificate</dt>
            <dd>{enrichment.tls_issuer || 'not examined'}</dd>
            {enrichment.failure_reason ? (
              <>
                <dt>Capture failure</dt>
                <dd className="warn-text">{enrichment.failure_reason}</dd>
              </>
            ) : null}
            <dt>Screenshot</dt>
            <dd>
              {enrichment.screenshot_path ? (
                <a href={`/api/evidence/${record.domain}/${enrichment.screenshot_path.split('/').pop()}`}>
                  View captured screenshot
                </a>
              ) : (
                <span className="muted">no headless browser on this machine</span>
              )}
            </dd>
            {(enrichment.snapshots || []).length ? (
              <>
                <dt>Page snapshots</dt>
                <dd>
                  {(enrichment.snapshots || []).map((snapshot, index) => (
                    <a
                      key={index}
                      className="mono small"
                      href={`/api/evidence/${record.domain}/${snapshot.path.split('/').pop()}`}
                      style={{ marginRight: 10 }}
                    >
                      {snapshot.sha256.slice(0, 12)}
                    </a>
                  ))}
                </dd>
              </>
            ) : null}
          </dl>
          {enrichment.pages && enrichment.pages.length > 1 ? (
            <>
              <h4>Pages visited</h4>
              <ul className="list">
                {enrichment.pages.map((page, index) => (
                  <li key={index} className="mono small">
                    {page.final_url} {page.http_status ? `(${page.http_status})` : ''}{' '}
                    {page.failure_reason ? <span className="warn-text">— {page.failure_reason}</span> : null}
                  </li>
                ))}
              </ul>
            </>
          ) : null}
        </div>
      </div>

      <div className="card">
        <h3>Red flags that fired</h3>
        <table className="grid compact">
          <thead>
            <tr>
              <th>Flag</th>
              <th>Reason</th>
              <th>Weight</th>
            </tr>
          </thead>
          <tbody>
            {triggered.map((item) => (
              <tr key={item.flag}>
                <td>{item.label}</td>
                <td>{item.reason}</td>
                <td>{item.weight}</td>
              </tr>
            ))}
            {!triggered.length ? (
              <tr>
                <td colSpan={3} className="empty">
                  No red flags fired.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
        {floors.length ? (
          <div className="floor-note">
            <strong>Minimum score applied:</strong>
            <ul className="list small">
              {floors.map((item) => (
                <li key={item.flag}>{item.reason}</li>
              ))}
            </ul>
          </div>
        ) : null}
        {clean.length ? (
          <details>
            <summary className="muted">{clean.length} criteria checked and clean</summary>
            <ul className="list small">
              {clean.map((item) => (
                <li key={item.flag}>
                  <strong>{item.label}:</strong> {item.reason}
                </li>
              ))}
            </ul>
          </details>
        ) : null}
      </div>

      <div className="card">
        <h3>Payment intelligence</h3>
        <p className="muted small">
          Payment risk {assessment.payment_risk_pct === null || assessment.payment_risk_pct === undefined
            ? 'not scored'
            : `${assessment.payment_risk_pct}%`}
          . Read from the page and from the complaint text. No payment was made.
        </p>
        <table className="grid compact">
          <thead>
            <tr>
              <th>Mode</th>
              <th>Value</th>
              <th>Where it was found</th>
            </tr>
          </thead>
          <tbody>
            {(record.payment_findings || []).map((finding, index) => (
              <tr key={index}>
                <td>{MODE_LABELS[finding.mode] || finding.mode}</td>
                <td className="mono">{finding.value || '—'}</td>
                <td className="small">{finding.evidence || '—'}</td>
              </tr>
            ))}
            {!(record.payment_findings || []).length ? (
              <tr>
                <td colSpan={3} className="empty">
                  No payment route was found on the captured pages.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>

      <div className="columns">
        <div className="card">
          <h3>Complaints naming this domain</h3>
          <ul className="list">
            {(record.complaints || []).map((complaint) => (
              <li key={complaint.complaint_id}>
                <strong className="mono">{complaint.complaint_id}</strong> · {complaint.received_date} ·{' '}
                {complaint.district} · {complaint.category}
                <p className="small muted">{complaint.additional_info}</p>
              </li>
            ))}
            {!(record.complaints || []).length ? <li className="muted">No complaint on record.</li> : null}
          </ul>
        </div>

        <div className="card">
          <h3>Shared indicators (cross-case links)</h3>
          <ul className="list small">
            {(record.related || []).map((item, index) => (
              <li key={index}>
                <span className="mono">{item.kind}</span> {item.value} → {item.complaint_id}
              </li>
            ))}
            {!(record.related || []).length ? <li className="muted">No shared indicator with another complaint.</li> : null}
          </ul>
          <h4>Shared infrastructure</h4>
          <ul className="list small">
            {(record.infrastructure || []).map((cluster, index) => (
              <li key={index}>
                <strong>{cluster.label}:</strong> <span className="mono">{cluster.key}</span>
                <div className="muted">also on it: {cluster.domains.join(', ')}</div>
              </li>
            ))}
            {!(record.infrastructure || []).length ? (
              <li className="muted">No shared hosting, nameserver or certificate cluster yet.</li>
            ) : null}
          </ul>
          <h4>Similar known domains</h4>
          <ul className="list small">
            {((record.correlation && record.correlation.similar_domains) || []).map((item, index) => (
              <li key={index}>
                <span className="mono">{item.domain}</span> · {item.technique} · {item.status}
              </li>
            ))}
            {!((record.correlation && record.correlation.similar_domains) || []).length ? (
              <li className="muted">None found.</li>
            ) : null}
          </ul>
        </div>
      </div>

      <div className="card">
        <h3>Human verification</h3>
        <p className="muted small">
          A notice can only be drafted after an officer has reviewed the classification. The reviewer, time and
          remarks are written to the audit log.
        </p>
        <textarea
          rows={3}
          placeholder="Reviewer remarks"
          value={remarks}
          onChange={(event) => setRemarks(event.target.value)}
        />
        <label className="small muted" style={{ display: 'block', margin: '8px 0 4px' }}>
          Re-categorise, if the AI classification is wrong
        </label>
        <select value={reclassify} onChange={(event) => setReclassify(event.target.value)}>
          <option value="">Keep AI classification</option>
          {Object.entries(TYPE_OPTIONS).map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
        <div className="toolbar">
          {REVIEW_OPTIONS.map(([value, label]) => (
            <button key={value} className="ghost" onClick={() => review(value)} disabled={busy === 'review'}>
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="columns">
        <div className="card">
          <h3>Draft notices</h3>
          <ul className="list small">
            {(record.notices || []).map((notice, index) => (
              <li key={index}>
                <span className="mono">{notice.reference || notice.domain}</span> · {notice.created_at}
                <div>
                  {notice.docx_download ? <a href={notice.docx_download}>DOCX</a> : null}
                  {notice.pdf_download ? <a href={notice.pdf_download}> PDF</a> : null}
                </div>
              </li>
            ))}
            {!(record.notices || []).length ? <li className="muted">No notice drafted yet.</li> : null}
          </ul>
        </div>
        <div className="card">
          <h3>Capture history &amp; alerts</h3>
          <ul className="list small">
            {(record.history || []).map((item) => (
              <li key={item.id} className="mono">
                {item.checked_at} · {item.http_status || item.failure_reason || 'n/a'} ·{' '}
                {(item.snapshot_sha256 || '').slice(0, 16)}
              </li>
            ))}
          </ul>
          <h4>Alerts</h4>
          <ul className="list small">
            {(record.alerts || []).map((alert) => (
              <li key={alert.id}>
                <strong>{alert.kind}</strong> · {alert.created_at}
                <div className="muted">{alert.detail}</div>
              </li>
            ))}
            {!(record.alerts || []).length ? <li className="muted">No alerts.</li> : null}
          </ul>
        </div>
      </div>
    </section>
  )
}

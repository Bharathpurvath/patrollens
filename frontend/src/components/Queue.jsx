import React, { useCallback, useEffect, useRef, useState } from 'react'
import { get, post, upload } from '../api.js'
import { useLang } from '../i18n.jsx'
import { enumLabel } from '../enums.js'

const LEVEL_CLASS = {
  Critical: 'pill critical',
  High: 'pill high',
  Medium: 'pill medium',
  Low: 'pill low'
}

export default function Queue({ stats, onOpen, onChanged }) {
  const { t } = useLang()
  const [rows, setRows] = useState([])
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const fileRef = useRef(null)

  const load = useCallback(() => {
    get('/api/queue')
      .then((data) => setRows(data.domains || []))
      .catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    load()
  }, [load])

  async function seedDemo() {
    setBusy('demo')
    setError('')
    setMessage('')
    try {
      const result = await post('/api/demo/seed')
      setMessage(
        `Loaded ${result.ingest.rows_imported} complaints, ${result.intel_seeded} intelligence records, ` +
          `assessed ${result.assessed.length} websites.`
      )
      load()
      onChanged && onChanged()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  async function ingest(event) {
    const file = event.target.files && event.target.files[0]
    if (!file) return
    setBusy('ingest')
    setError('')
    setMessage('')
    try {
      const result = await upload('/api/ingest', file)
      const skipped = result.rows_skipped.length
      setMessage(
        `Read ${result.rows_read} rows, imported ${result.rows_imported}, ` +
          `${result.indicators} indicators, ${result.domains.length} domains` +
          (skipped ? `, ${skipped} row(s) skipped with a reason` : '')
      )
      for (const domain of result.domains) {
        await post(`/api/domains/${encodeURIComponent(domain)}/assess`, { capture: true })
      }
      load()
      onChanged && onChanged()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  async function assess(domain) {
    setBusy(domain)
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

  return (
    <section>
      <div className="stat-row">
        <Stat label={t('stat.complaints')} value={stats ? stats.complaints : '-'} />
        <Stat label={t('stat.indicators')} value={stats ? stats.indicators : '-'} />
        <Stat label={t('stat.domains')} value={stats ? stats.domains : '-'} />
        <Stat label={t('stat.highRisk')} value={stats ? stats.high_risk : '-'} tone="danger" />
        <Stat label={t('stat.pending')} value={stats ? stats.pending_review : '-'} tone="warn" />
        <Stat label={t('stat.alerts')} value={stats ? stats.alerts : '-'} />
      </div>

      <div className="toolbar">
        <button className="primary" onClick={seedDemo} disabled={busy === 'demo'}>
          {busy === 'demo' ? '…' : t('queue.loadSample')}
        </button>
        <label className="file-button">
          {busy === 'ingest' ? '…' : t('queue.ingest')}
          <input ref={fileRef} type="file" accept=".xlsx,.xlsm,.csv" onChange={ingest} disabled={busy === 'ingest'} />
        </label>
        <a className="link-button" href="/api/export/records.csv">
          {t('queue.export')}
        </a>
      </div>

      {message ? <div className="banner ok">{message}</div> : null}
      {error ? <div className="banner error">{error}</div> : null}

      <table className="grid">
        <thead>
          <tr>
            <th>{t('queue.col.domain')}</th>
            <th>{t('queue.col.complaints')}</th>
            <th>{t('queue.col.type')}</th>
            <th>{t('queue.col.risk')}</th>
            <th>{t('queue.col.level')}</th>
            <th>{t('queue.col.intel')}</th>
            <th>{t('queue.col.review')}</th>
            <th>{t('queue.col.action')}</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.domain} className="clickable" onClick={() => onOpen(row.domain)}>
              <td className="mono">{row.domain}</td>
              <td>{row.complaints}</td>
              <td>{row.website_type ? enumLabel(t, row.website_type) : <span className="muted">{t('value.notAssessed')}</span>}</td>
              <td>{row.risk_pct === null || row.risk_pct === undefined ? '-' : `${row.risk_pct}%`}</td>
              <td>{row.risk_level ? <span className={LEVEL_CLASS[row.risk_level] || 'pill'}>{t('risk.' + String(row.risk_level).toLowerCase())}</span> : '-'}</td>
              <td>{enumLabel(t, row.intel_status || 'new')}</td>
              <td>{row.human_status ? enumLabel(t, row.human_status) : '-'}</td>
              <td>{row.action_recommended ? enumLabel(t, row.action_recommended) : '-'}</td>
              <td className="right">
                <button
                  className="ghost"
                  onClick={(event) => {
                    event.stopPropagation()
                    assess(row.domain)
                  }}
                  disabled={busy === row.domain}
                >
                  {busy === row.domain ? '…' : t('queue.recapture')}
                </button>
              </td>
            </tr>
          ))}
          {!rows.length ? (
            <tr>
              <td colSpan={9} className="empty">
                {t('queue.empty')}
              </td>
            </tr>
          ) : null}
        </tbody>
      </table>
    </section>
  )
}

function Stat({ label, value, tone }) {
  return (
    <div className={tone ? `stat ${tone}` : 'stat'}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  )
}

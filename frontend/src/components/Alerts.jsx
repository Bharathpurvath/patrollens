import React, { useCallback, useEffect, useState } from 'react'
import { get, post } from '../api.js'
import { useLang } from '../i18n.jsx'

export default function Alerts({ onChanged }) {
  const { t } = useLang()
  const [alerts, setAlerts] = useState([])
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [feeds, setFeeds] = useState(null)
  const [error, setError] = useState('')

  const load = useCallback(() => {
    get('/api/alerts')
      .then((data) => setAlerts(data.alerts || []))
      .catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    load()
  }, [load])

  async function runMonitor() {
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const result = await post('/api/monitor/run')
      setMessage(
        `Re-checked ${result.checked} website(s). ${result.alerts.length} change(s) detected.`
      )
      load()
      onChanged && onChanged()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  async function refreshFeeds() {
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const result = await post('/api/intel/feeds/refresh', { sources: ['openphish', 'phishing_army'] })
      const ok = result.feeds.filter((f) => f.ok)
      const failed = result.feeds.filter((f) => !f.ok)
      setFeeds(result)
      setMessage(
        `Imported ${result.imported} domains from ${ok.length} feed(s).` +
          (failed.length ? ` Unavailable: ${failed.map((f) => f.name).join(', ')}.` : '')
      )
      onChanged && onChanged()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  async function acknowledge(id) {
    try {
      await post(`/api/alerts/${id}/acknowledge`)
      load()
      onChanged && onChanged()
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <section>
      <div className="toolbar">
        <button className="primary" onClick={runMonitor} disabled={busy}>
          {busy ? '…' : t('monitor.run')}
        </button>
        <button className="ghost" onClick={refreshFeeds} disabled={busy}>
          {t('monitor.feeds')}
        </button>
        <span className="muted small">{t('alerts.note')}</span>
      </div>

      {message ? <div className="banner ok">{message}</div> : null}
      {feeds ? (
        <ul className="list small">
          {feeds.feeds.map((feed) => (
            <li key={feed.source}>
              <strong>{feed.name}</strong>:{' '}
              {feed.ok ? `${feed.domains} domains listed, ${feed.written} written to the register` : `unavailable - ${feed.error}`}
            </li>
          ))}
        </ul>
      ) : null}
      {error ? <div className="banner error">{error}</div> : null}

      <table className="grid">
        <thead>
          <tr>
            <th>{t('alerts.col.when')}</th>
            <th>{t('alerts.col.domain')}</th>
            <th>{t('alerts.col.change')}</th>
            <th>{t('alerts.col.detail')}</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {alerts.map((alert) => (
            <tr key={alert.id}>
              <td className="small">{alert.created_at}</td>
              <td className="mono">{alert.domain}</td>
              <td>{alert.kind}</td>
              <td className="small">{alert.detail}</td>
              <td className="right">
                <button className="ghost" onClick={() => acknowledge(alert.id)}>
                  {t('alerts.ack')}
                </button>
              </td>
            </tr>
          ))}
          {!alerts.length ? (
            <tr>
              <td colSpan={5} className="empty">
                {t('alerts.empty')}
              </td>
            </tr>
          ) : null}
        </tbody>
      </table>
    </section>
  )
}

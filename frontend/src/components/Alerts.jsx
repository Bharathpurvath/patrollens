import React, { useCallback, useEffect, useState } from 'react'
import { get, post } from '../api.js'

export default function Alerts({ onChanged }) {
  const [alerts, setAlerts] = useState([])
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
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
          {busy ? 'Re-checking websites…' : 'Run monitoring check now'}
        </button>
        <span className="muted small">
          Re-captures every medium, high and blacklisted website and reports what changed since the last capture.
        </span>
      </div>

      {message ? <div className="banner ok">{message}</div> : null}
      {error ? <div className="banner error">{error}</div> : null}

      <table className="grid">
        <thead>
          <tr>
            <th>When</th>
            <th>Domain</th>
            <th>Change</th>
            <th>Detail</th>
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
                  Acknowledge
                </button>
              </td>
            </tr>
          ))}
          {!alerts.length ? (
            <tr>
              <td colSpan={5} className="empty">
                No open alerts. Run a monitoring check to compare each website with its last capture.
              </td>
            </tr>
          ) : null}
        </tbody>
      </table>
    </section>
  )
}

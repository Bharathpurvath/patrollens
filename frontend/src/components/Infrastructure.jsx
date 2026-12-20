import React, { useCallback, useEffect, useState } from 'react'
import { get, post } from '../api.js'

const KIND_LABEL = {
  shared_ip: 'Shared IP address',
  shared_nameservers: 'Shared nameservers',
  shared_certificate: 'Same certificate'
}

export default function Infrastructure() {
  const [data, setData] = useState(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const load = useCallback(() => {
    get('/api/infrastructure')
      .then(setData)
      .catch((e) => setError(e.message))
  }, [])

  useEffect(load, [load])

  async function captureReference() {
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const result = await post('/api/infrastructure/capture', { domains: ['example.com', 'example.net', 'example.org'] })
      setData(result.clusters)
      const failed = result.captured.filter((c) => c.failure_reason)
      setMessage(
        `Captured ${result.captured.length - failed.length} of ${result.captured.length} reference domains. ` +
          `${result.clusters.total_clusters} cluster(s) found across ${result.clusters.captured_domains} captured domains.`
      )
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const groups = data
    ? [
        ['shared_ip', data.shared_ip || []],
        ['shared_nameservers', data.shared_nameservers || []],
        ['shared_certificate', data.shared_certificate || []]
      ]
    : []

  return (
    <section>
      <div className="toolbar">
        <button className="primary" onClick={captureReference} disabled={busy}>
          {busy ? 'Capturing…' : 'Capture reference set'}
        </button>
        <span className="muted small">
          Captures example.com, example.net and example.org for infrastructure correlation only. They are never scored
          as suspects and never enter the queue. Needs internet; the application works without it.
        </span>
      </div>

      {message ? <div className="banner ok">{message}</div> : null}
      {error ? <div className="banner error">{error}</div> : null}

      {data ? (
        <p className="muted small">
          {data.captured_domains} domains captured, {data.total_clusters} cluster(s) found. A cluster needs at least two
          domains on the same signal.
        </p>
      ) : null}

      {groups.map(([kind, list]) => (
        <div className="card" key={kind}>
          <h3>{KIND_LABEL[kind]}</h3>
          {list.length ? (
            <table className="grid compact">
              <thead>
                <tr>
                  <th>{KIND_LABEL[kind]}</th>
                  <th>Domains</th>
                </tr>
              </thead>
              <tbody>
                {list.map((cluster) => (
                  <tr key={cluster.key}>
                    <td className="mono small">{cluster.key.length > 60 ? `${cluster.key.slice(0, 60)}…` : cluster.key}</td>
                    <td>{cluster.domains.join(', ')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="muted">No cluster on this signal yet.</p>
          )}
        </div>
      ))}
    </section>
  )
}

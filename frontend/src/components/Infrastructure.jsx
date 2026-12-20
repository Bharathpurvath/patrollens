import React, { useCallback, useEffect, useState } from 'react'
import { get, post } from '../api.js'
import { useLang } from '../i18n.jsx'

const KIND_KEY = {
  shared_ip: 'infra.kind.ip',
  shared_nameservers: 'infra.kind.ns',
  shared_certificate: 'infra.kind.cert',
  shared_dns_provider: 'infra.kind.dns'
}

export default function Infrastructure() {
  const { t } = useLang()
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
        `${result.captured.length - failed.length} / ${result.captured.length} ${t('infra.referenceCaptured')}, ` +
          `${result.clusters.total_clusters} ${t('infra.clustersFound')}`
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
        ['shared_certificate', data.shared_certificate || []],
        ['shared_dns_provider', data.shared_dns_provider || []]
      ]
    : []

  return (
    <section>
      <div className="toolbar">
        <button className="primary" onClick={captureReference} disabled={busy}>
          {busy ? t('infra.capturing') : t('infra.capture')}
        </button>
        <span className="muted small">{t('infra.note')}</span>
      </div>

      {message ? <div className="banner ok">{message}</div> : null}
      {error ? <div className="banner error">{error}</div> : null}

      {data ? (
        <p className="muted small">
          {data.captured_domains} {t('infra.domainsCaptured')} · {data.total_clusters} {t('infra.clustersFound')}{' '}
          {t('infra.clusterRule')}
        </p>
      ) : null}

      {groups.map(([kind, list]) => (
        <div className="card" key={kind}>
          <h3>{t(KIND_KEY[kind])}</h3>
          {list.length ? (
            <table className="grid compact">
              <thead>
                <tr>
                  <th>{t(KIND_KEY[kind])}</th>
                  <th>{t('infra.col.domains')}</th>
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
            <p className="muted">{t('infra.noCluster')}</p>
          )}
        </div>
      ))}
    </section>
  )
}

import React, { useEffect, useState } from 'react'
import { get } from '../api.js'
import { useLang } from '../i18n.jsx'

export default function AuditLog() {
  const { t } = useLang()
  const [entries, setEntries] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    get('/api/audit')
      .then((data) => setEntries(data.entries || []))
      .catch((e) => setError(e.message))
  }, [])

  return (
    <section>
      {error ? <div className="banner error">{error}</div> : null}
      <p className="muted small">{t('audit.note')}</p>
      <table className="grid compact">
        <thead>
          <tr>
            <th>{t('audit.col.time')}</th>
            <th>{t('audit.col.actor')}</th>
            <th>{t('audit.col.action')}</th>
            <th>{t('audit.col.object')}</th>
            <th>{t('audit.col.detail')}</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((entry) => (
            <tr key={entry.id}>
              <td className="small mono">{entry.ts}</td>
              <td>{entry.actor}</td>
              <td>{entry.action}</td>
              <td className="mono small">
                {entry.object_type} {entry.object_id}
              </td>
              <td className="small muted">{entry.detail}</td>
            </tr>
          ))}
          {!entries.length ? (
            <tr>
              <td colSpan={5} className="empty">
                {t('audit.empty')}
              </td>
            </tr>
          ) : null}
        </tbody>
      </table>
    </section>
  )
}

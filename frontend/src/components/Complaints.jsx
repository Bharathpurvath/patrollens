import React, { useEffect, useState } from 'react'
import { get } from '../api.js'
import { useLang } from '../i18n.jsx'

export default function Complaints({ onOpenDomain }) {
  const { t } = useLang()
  const [complaints, setComplaints] = useState([])
  const [selected, setSelected] = useState(null)
  const [detail, setDetail] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    get('/api/complaints')
      .then((data) => setComplaints(data.complaints || []))
      .catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    if (!selected) {
      setDetail(null)
      return
    }
    get(`/api/complaints/${encodeURIComponent(selected)}`)
      .then(setDetail)
      .catch((e) => setError(e.message))
  }, [selected])

  return (
    <section>
      {error ? <div className="banner error">{error}</div> : null}
      <div className="columns">
        <div className="card">
          <h3>{t('nav.complaints')}</h3>
          <table className="grid compact">
            <thead>
              <tr>
                <th>{t('complaints.col.id')}</th>
                <th>{t('complaints.col.date')}</th>
                <th>{t('complaints.col.district')}</th>
                <th>{t('complaints.col.indicators')}</th>
              </tr>
            </thead>
            <tbody>
              {complaints.map((complaint) => (
                <tr
                  key={complaint.complaint_id}
                  className="clickable"
                  onClick={() => setSelected(complaint.complaint_id)}
                >
                  <td className="mono">{complaint.complaint_id}</td>
                  <td>{complaint.received_date}</td>
                  <td>{complaint.district}</td>
                  <td>{complaint.indicator_count}</td>
                </tr>
              ))}
              {!complaints.length ? (
                <tr>
                  <td colSpan={4} className="empty">
                    {t('complaints.empty')}
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>

        <div className="card">
          <h3>{t('complaints.extracted')}</h3>
          {!detail ? (
            <p className="muted">{t('complaints.select')}</p>
          ) : (
            <>
              <p className="small muted">{detail.complaint.additional_info}</p>
              <table className="grid compact">
                <thead>
                  <tr>
                    <th>{t('complaints.col.kind')}</th>
                    <th>{t('complaints.col.value')}</th>
                    <th>{t('complaints.col.source')}</th>
                  </tr>
                </thead>
                <tbody>
                  {detail.indicators.map((indicator) => (
                    <tr key={indicator.id}>
                      <td>{indicator.kind}</td>
                      <td className="mono">
                        {indicator.kind === 'domain' ? (
                          <button className="inline-link" onClick={() => onOpenDomain(indicator.normalized)}>
                            {indicator.normalized}
                          </button>
                        ) : (
                          indicator.normalized
                        )}
                      </td>
                      <td className="small muted">
                        {indicator.snippet || indicator.extractor}
                        {indicator.char_start !== null && indicator.char_start !== undefined ? (
                          <span className="mono"> [{indicator.char_start}-{indicator.char_end}]</span>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      </div>
    </section>
  )
}

import React, { useEffect, useState } from 'react'
import { get } from '../api.js'

export default function Complaints({ onOpenDomain }) {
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
          <h3>Complaints</h3>
          <table className="grid compact">
            <thead>
              <tr>
                <th>Complaint</th>
                <th>Date</th>
                <th>District</th>
                <th>Indicators</th>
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
                    No complaints loaded yet.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>

        <div className="card">
          <h3>Extracted indicators</h3>
          {!detail ? (
            <p className="muted">Select a complaint to see what was extracted from it.</p>
          ) : (
            <>
              <p className="small muted">{detail.complaint.additional_info}</p>
              <table className="grid compact">
                <thead>
                  <tr>
                    <th>Kind</th>
                    <th>Value</th>
                    <th>Source in the text</th>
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

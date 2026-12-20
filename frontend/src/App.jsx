import React, { useCallback, useEffect, useState } from 'react'
import { get, operator } from './api.js'
import Queue from './components/Queue.jsx'
import DomainDetail from './components/DomainDetail.jsx'
import Complaints from './components/Complaints.jsx'
import Alerts from './components/Alerts.jsx'
import AuditLog from './components/AuditLog.jsx'

const TABS = [
  { id: 'queue', label: 'Patrolling queue' },
  { id: 'complaints', label: 'Complaints' },
  { id: 'alerts', label: 'Monitoring' },
  { id: 'audit', label: 'Audit log' }
]

function domainFromHash() {
  const match = window.location.hash.match(/^#domain\/(.+)$/)
  return match ? decodeURIComponent(match[1]) : null
}

export default function App() {
  const [tab, setTab] = useState('queue')
  const [stats, setStats] = useState(null)
  const [selected, setSelected] = useState(domainFromHash)
  const [name, setName] = useState(operator())
  const [error, setError] = useState('')

  const refreshStats = useCallback(() => {
    get('/api/stats').then(setStats).catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    refreshStats()
  }, [refreshStats])

  useEffect(() => {
    function onHashChange() {
      setSelected(domainFromHash())
    }
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  function openDomain(domain) {
    setTab('queue')
    setSelected(domain)
    window.location.hash = `domain/${encodeURIComponent(domain)}`
  }

  function closeDomain() {
    setSelected(null)
    window.location.hash = ''
  }

  function changeName(value) {
    setName(value)
    localStorage.setItem('patrollens.operator', value || 'operator')
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="mark">PL</span>
          <div>
            <h1>PatrolLens</h1>
            <p>Cyber Patrolling &amp; Digital Intelligence console</p>
          </div>
        </div>
        <div className="topbar-right">
          <label className="operator">
            <span>Reviewing officer</span>
            <input value={name} onChange={(event) => changeName(event.target.value)} placeholder="Your name" />
          </label>
          <span className="tag">Local prototype</span>
        </div>
      </header>

      {error ? <div className="banner error">{error}</div> : null}

      <nav className="tabs">
        {TABS.map((item) => (
          <button
            key={item.id}
            className={tab === item.id && !selected ? 'tab active' : 'tab'}
            onClick={() => {
              setTab(item.id)
              closeDomain()
            }}
          >
            {item.label}
          </button>
        ))}
        {stats ? (
          <span className="tab-stats">
            {stats.complaints} complaints · {stats.domains} domains · {stats.pending_review} awaiting review
          </span>
        ) : null}
      </nav>

      <main>
        {selected ? (
          <DomainDetail domain={selected} onBack={closeDomain} onChanged={refreshStats} />
        ) : null}
        {!selected && tab === 'queue' ? (
          <Queue stats={stats} onOpen={openDomain} onChanged={refreshStats} />
        ) : null}
        {!selected && tab === 'complaints' ? <Complaints onOpenDomain={openDomain} /> : null}
        {!selected && tab === 'alerts' ? <Alerts onChanged={refreshStats} /> : null}
        {!selected && tab === 'audit' ? <AuditLog /> : null}
      </main>

      <footer>
        Every score is decision support. Human verification is recorded before any enforcement action.
      </footer>
    </div>
  )
}

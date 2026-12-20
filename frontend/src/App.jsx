import React, { useCallback, useEffect, useState } from 'react'
import { get, post } from './api.js'
import Queue from './components/Queue.jsx'
import DomainDetail from './components/DomainDetail.jsx'
import Complaints from './components/Complaints.jsx'
import Alerts from './components/Alerts.jsx'
import AuditLog from './components/AuditLog.jsx'
import Users from './components/Users.jsx'
import Infrastructure from './components/Infrastructure.jsx'
import Login from './components/Login.jsx'

const OFFICER_TABS = [
  { id: 'queue', label: 'Patrolling queue' },
  { id: 'complaints', label: 'Complaints' },
  { id: 'alerts', label: 'Monitoring' },
  { id: 'infrastructure', label: 'Infrastructure' }
]

const ADMIN_TABS = [
  { id: 'users', label: 'Accounts' },
  { id: 'audit', label: 'Audit log' }
]

function domainFromHash() {
  const match = window.location.hash.match(/^#domain\/(.+)$/)
  return match ? decodeURIComponent(match[1]) : null
}

export default function App() {
  const [user, setUser] = useState(null)
  const [checked, setChecked] = useState(false)
  const [tab, setTab] = useState('queue')
  const [stats, setStats] = useState(null)
  const [selected, setSelected] = useState(domainFromHash)
  const [error, setError] = useState('')

  const refreshStats = useCallback(() => {
    get('/api/stats').then(setStats).catch((e) => {
      if (e.status === 401) setUser(null)
    })
  }, [])

  useEffect(() => {
    get('/api/auth/me')
      .then((me) => {
        setUser(me)
        setTab(me.role === 'administrator' ? 'users' : 'queue')
      })
      .catch(() => setUser(null))
      .finally(() => setChecked(true))
  }, [])

  useEffect(() => {
    if (user) refreshStats()
  }, [user, refreshStats])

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

  async function signOut() {
    try {
      await post('/api/auth/logout')
    } catch {
      /* signing out locally regardless */
    }
    setUser(null)
    setSelected(null)
    window.location.hash = ''
  }

  if (!checked) {
    return <div className="login-wrap"><p className="muted">Loading…</p></div>
  }

  if (!user) {
    return <Login onSignedIn={(me) => {
      setUser(me)
      setTab(me.role === 'administrator' ? 'users' : 'queue')
    }} />
  }

  const tabs = user.role === 'administrator' ? ADMIN_TABS : OFFICER_TABS
  const activeTab = tabs.some((item) => item.id === tab) ? tab : tabs[0].id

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
          <span className="who">
            <strong>{user.display_name || user.username}</strong>
            <span>{user.role_label || user.role}</span>
          </span>
          <button className="ghost on-dark" onClick={signOut}>Sign out</button>
        </div>
      </header>

      {error ? <div className="banner error">{error}</div> : null}

      <nav className="tabs">
        {tabs.map((item) => (
          <button
            key={item.id}
            className={activeTab === item.id && !selected ? 'tab active' : 'tab'}
            onClick={() => {
              setTab(item.id)
              closeDomain()
            }}
          >
            {item.label}
          </button>
        ))}
        {stats && user.role !== 'administrator' ? (
          <span className="tab-stats">
            {stats.complaints} complaints · {stats.domains} domains · {stats.pending_review} awaiting review
          </span>
        ) : null}
      </nav>

      <main>
        {selected ? <DomainDetail domain={selected} onBack={closeDomain} onChanged={refreshStats} /> : null}
        {!selected && activeTab === 'queue' ? (
          <Queue stats={stats} onOpen={openDomain} onChanged={refreshStats} />
        ) : null}
        {!selected && activeTab === 'complaints' ? <Complaints onOpenDomain={openDomain} /> : null}
        {!selected && activeTab === 'alerts' ? <Alerts onChanged={refreshStats} /> : null}
        {!selected && activeTab === 'infrastructure' ? <Infrastructure /> : null}
        {!selected && activeTab === 'audit' ? <AuditLog /> : null}
        {!selected && activeTab === 'users' ? <Users /> : null}
      </main>

      <footer>
        Every score is decision support. Human verification is recorded before any enforcement action.
      </footer>
    </div>
  )
}

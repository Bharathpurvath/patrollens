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
import { LangProvider, useLang } from './i18n.jsx'

const OFFICER_TABS = [
  { id: 'queue', label: 'nav.queue' },
  { id: 'complaints', label: 'nav.complaints' },
  { id: 'alerts', label: 'nav.alerts' },
  { id: 'infrastructure', label: 'nav.infrastructure' }
]

const ADMIN_TABS = [
  { id: 'users', label: 'nav.users' },
  { id: 'audit', label: 'nav.audit' }
]

function domainFromHash() {
  const match = window.location.hash.match(/^#domain\/(.+)$/)
  return match ? decodeURIComponent(match[1]) : null
}

function Shell() {
  const { lang, setLang, t } = useLang()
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
            <h1>{t('app.name')}</h1>
            <p>{t('app.tagline')}</p>
          </div>
        </div>
        <div className="topbar-right">
          <span className="who">
            <strong>{user.display_name && user.display_name !== 'Investigating Officer' ? user.display_name : (user.role === 'administrator' ? t('role.admin') : t('role.officer'))}</strong>
            {user.display_name && user.display_name !== (user.role_label || user.role) ? (
              <span>{user.role === 'administrator' ? t('role.admin') : user.role === 'investigating_officer' ? t('role.officer') : (user.role_label || user.role)}</span>
            ) : null}
          </span>
          <button
            className="ghost on-dark"
            onClick={() => setLang(lang === 'ta' ? 'en' : 'ta')}
            title="Interface language"
          >
            {lang === 'ta' ? 'English' : 'தமிழ்'}
          </button>
          <button className="ghost on-dark" onClick={signOut}>{t('nav.signOut')}</button>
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
            {t(item.label)}
          </button>
        ))}
        {stats && user.role !== 'administrator' ? (
          <span className="tab-stats">
            {stats.complaints} {t('stat.complaints')} · {stats.domains} {t('stat.domains')} · {stats.pending_review} {t('stat.pending')}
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

      <footer>{t('footer.note')}</footer>
    </div>
  )
}

export default function App() {
  return (
    <LangProvider>
      <Shell />
    </LangProvider>
  )
}

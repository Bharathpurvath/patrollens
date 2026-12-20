import React, { useState } from 'react'
import { post } from '../api.js'
import { useLang } from '../i18n.jsx'

export default function Login({ onSignedIn }) {
  const { t } = useLang()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const user = await post('/api/auth/login', { username, password })
      onSignedIn(user)
    } catch (e) {
      setError(e.message || 'Could not sign in.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-wrap">
      <form className="login-card" onSubmit={submit}>
        <div className="brand login-brand">
          <span className="mark">PL</span>
          <div>
            <h1>{t('app.name')}</h1>
            <p>{t('app.tagline')}</p>
          </div>
        </div>
        <label>
          <span>{t('login.username')}</span>
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoFocus />
        </label>
        <label>
          <span>{t('login.password')}</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {error ? <div className="banner error">{error}</div> : null}
        <button className="primary" type="submit" disabled={busy}>
          {busy ? t('login.signingIn') : t('login.signIn')}
        </button>
        <p className="muted small">
          First run creates an administrator and an officer account. The passwords are written once to
          <span className="mono"> data/initial_credentials.txt</span> on this machine.
        </p>
      </form>
    </div>
  )
}

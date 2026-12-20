import React, { useState } from 'react'
import { post } from '../api.js'

export default function Login({ onSignedIn }) {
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
            <h1>PatrolLens</h1>
            <p>Cyber Patrolling &amp; Digital Intelligence console</p>
          </div>
        </div>
        <label>
          <span>Username</span>
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoFocus />
        </label>
        <label>
          <span>Password</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {error ? <div className="banner error">{error}</div> : null}
        <button className="primary" type="submit" disabled={busy}>
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
        <p className="muted small">
          First run creates an administrator and an officer account. The passwords are written once to
          <span className="mono"> data/initial_credentials.txt</span> on this machine.
        </p>
      </form>
    </div>
  )
}

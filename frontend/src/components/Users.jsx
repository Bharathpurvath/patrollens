import React, { useEffect, useState } from 'react'
import { get, post } from '../api.js'

const ROLES = {
  investigating_officer: 'Investigating Officer',
  administrator: 'Administrator'
}

export default function Users() {
  const [users, setUsers] = useState([])
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [form, setForm] = useState({ username: '', display_name: '', password: '', role: 'investigating_officer' })

  function load() {
    get('/api/users')
      .then((data) => setUsers(data.users || []))
      .catch((e) => setError(e.message))
  }

  useEffect(load, [])

  async function create(event) {
    event.preventDefault()
    setError('')
    setMessage('')
    try {
      await post('/api/users', form)
      setMessage(`Account ${form.username} created.`)
      setForm({ username: '', display_name: '', password: '', role: 'investigating_officer' })
      load()
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <section>
      <div className="columns">
        <div className="card">
          <h3>Accounts</h3>
          <table className="grid compact">
            <thead>
              <tr>
                <th>Username</th>
                <th>Name</th>
                <th>Role</th>
                <th>Active</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.username}>
                  <td className="mono">{user.username}</td>
                  <td>{user.display_name}</td>
                  <td>{ROLES[user.role] || user.role}</td>
                  <td>{user.active ? 'yes' : 'no'}</td>
                  <td className="small">{user.created_at}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small">
            An administrator manages accounts and reads the audit log. An investigating officer does the case
            work and cannot manage accounts. Neither role can do the other's job.
          </p>
        </div>

        <div className="card">
          <h3>Add an account</h3>
          <form onSubmit={create} className="stack">
            <label>
              <span>Username</span>
              <input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
            </label>
            <label>
              <span>Full name</span>
              <input value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
            </label>
            <label>
              <span>Role</span>
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                <option value="investigating_officer">Investigating Officer</option>
                <option value="administrator">Administrator</option>
              </select>
            </label>
            <label>
              <span>Initial password (10 characters or more)</span>
              <input
                type="password"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
            </label>
            <button className="primary" type="submit">Create account</button>
          </form>
          {message ? <div className="banner ok">{message}</div> : null}
          {error ? <div className="banner error">{error}</div> : null}
        </div>
      </div>
    </section>
  )
}

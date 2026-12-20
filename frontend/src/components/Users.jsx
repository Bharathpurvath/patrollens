import React, { useEffect, useState } from 'react'
import { get, post } from '../api.js'
import { useLang } from '../i18n.jsx'

const ROLE_KEY = {
  investigating_officer: 'role.officer',
  administrator: 'role.admin'
}

export default function Users() {
  const { t } = useLang()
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
          <h3>{t('nav.users')}</h3>
          <table className="grid compact">
            <thead>
              <tr>
                <th>{t('users.col.username')}</th>
                <th>{t('users.col.name')}</th>
                <th>{t('users.col.role')}</th>
                <th>{t('users.col.active')}</th>
                <th>{t('users.col.created')}</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.username}>
                  <td className="mono">{user.username}</td>
                  <td>{user.display_name}</td>
                  <td>{ROLE_KEY[user.role] ? t(ROLE_KEY[user.role]) : user.role}</td>
                  <td>{user.active ? 'yes' : 'no'}</td>
                  <td className="small">{user.created_at}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small">{t('users.rolesNote')}</p>
        </div>

        <div className="card">
          <h3>{t('users.add')}</h3>
          <form onSubmit={create} className="stack">
            <label>
              <span>{t('users.col.username')}</span>
              <input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
            </label>
            <label>
              <span>{t('users.fullName')}</span>
              <input value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
            </label>
            <label>
              <span>{t('users.col.role')}</span>
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                <option value="investigating_officer">{t('role.officer')}</option>
                <option value="administrator">{t('role.admin')}</option>
              </select>
            </label>
            <label>
              <span>{t('users.initialPassword')}</span>
              <input
                type="password"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
            </label>
            <button className="primary" type="submit">{t('users.create')}</button>
          </form>
          {message ? <div className="banner ok">{message}</div> : null}
          {error ? <div className="banner error">{error}</div> : null}
        </div>
      </div>
    </section>
  )
}

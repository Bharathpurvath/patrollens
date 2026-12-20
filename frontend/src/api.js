// Thin wrapper around the PatrolLens API.
// The operator name is sent as a header so that every action lands in the audit
// log with a name against it.

function operator() {
  return localStorage.getItem('patrollens.operator') || 'operator'
}

async function handle(response) {
  const text = await response.text()
  let payload = null
  try {
    payload = text ? JSON.parse(text) : null
  } catch {
    payload = text
  }
  if (!response.ok) {
    const detail = payload && payload.detail ? payload.detail : response.statusText
    const error = new Error(detail)
    error.status = response.status
    throw error
  }
  return payload
}

export function get(path) {
  return fetch(path, { headers: { 'X-Operator': operator() } }).then(handle)
}

export function post(path, body) {
  return fetch(path, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body)
  }).then(handle)
}

export function upload(path, file) {
  const data = new FormData()
  data.append('file', file)
  return fetch(path, {
    method: 'POST',
    credentials: 'same-origin',
    body: data
  }).then(handle)
}

export { operator }

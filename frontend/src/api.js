const KEY = 'gw_token'

export const tokenStore = {
  get() { try { return localStorage.getItem(KEY) } catch { return null } },
  set(t) { try { t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY) } catch { /* private mode */ } },
}

export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status }
}

function messageFrom(body, status) {
  const d = body && body.detail
  if (typeof d === 'string') return d
  if (Array.isArray(d) && d.length) return String(d[0].msg || '').replace(/^Value error, /, '') || 'Check the details and try again.'
  return `Something went wrong (${status}). Try again.`
}

export async function api(path, { method = 'GET', body, signal } = {}) {
  const headers = {}
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  let res
  try {
    res = await fetch(`/api${path}`, { method, headers, signal, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch (e) {
    if (e.name === 'AbortError') throw e
    throw new ApiError('Cannot reach the server. Check your connection.', 0)
  }
  let data = null
  try { data = await res.json() } catch { /* empty body */ }
  if (!res.ok) throw new ApiError(messageFrom(data, res.status), res.status)
  return data
}

export const inr = (n) => '₹' + Number(n).toLocaleString('en-IN')

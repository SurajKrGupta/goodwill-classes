import { useEffect, useState } from 'react'
import { api } from './api.js'

/** GET a path; re-runs when path changes. Returns {data, error, loading}. */
export function useGet(path) {
  const [state, setState] = useState({ data: null, error: '', loading: true })
  useEffect(() => {
    if (path === null) return
    const ctrl = new AbortController()
    setState((s) => ({ ...s, loading: true, error: '' }))
    api(path, { signal: ctrl.signal })
      .then((data) => setState({ data, error: '', loading: false }))
      .catch((e) => { if (e.name !== 'AbortError') setState({ data: null, error: e.message, loading: false }) })
    return () => ctrl.abort()
  }, [path])
  return state
}

export function useDebouncedPost(path, payload, enabled, delay = 250) {
  const [state, setState] = useState({ data: null, error: '' })
  const key = JSON.stringify(payload)
  useEffect(() => {
    if (!enabled) { setState({ data: null, error: '' }); return }
    const ctrl = new AbortController()
    const t = setTimeout(() => {
      api(path, { method: 'POST', body: JSON.parse(key), signal: ctrl.signal })
        .then((data) => setState({ data, error: '' }))
        .catch((e) => { if (e.name !== 'AbortError') setState({ data: null, error: e.message }) })
    }, delay)
    return () => { clearTimeout(t); ctrl.abort() }
  }, [path, key, enabled, delay])
  return state
}

export function Async({ state, children }) {
  if (state.loading) return <p className="skeleton" role="status">Loading…</p>
  if (state.error) return <p className="err" role="alert">{state.error}</p>
  return children(state.data)
}

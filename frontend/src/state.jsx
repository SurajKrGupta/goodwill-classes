import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { api, tokenStore } from './api.js'

const Ctx = createContext(null)
export const useApp = () => useContext(Ctx)

// Only used if /api/site cannot be reached, so the page is still usable.
const FALLBACK_SITE = {
  brand: { name: 'GOODWILL CLASSES' },
  hero: { eyebrow: 'Government exam preparation', headline: 'Prepare with goodwill. Score with proof.', highlight: 'Score', lede: 'Live batches, free classes and full-length tests.', primary_cta: 'Browse batches', secondary_cta: 'Take the free quiz', facts: [] },
  contact: { heading: 'Questions about a batch?', blurb: 'Ask about courses, account help or feedback.', email: '', phone: '' },
  footer: { tagline: '', copyright: '© Goodwill Classes' },
  social: { youtube: '', instagram: '', telegram: '', facebook: '' },
  announcement: { enabled: false, text: '' },
}

export function Providers({ children }) {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(false)
  const [toast, setToast] = useState('')
  const [modal, setModal] = useState(null) // {type:'auth'|'course'|'account', ...}
  const [site, setSite] = useState(null)
  const [path, setPath] = useState(window.location.pathname)
  const timer = useRef()

  const notify = useCallback((msg) => {
    setToast(msg)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setToast(''), 3400)
  }, [])

  const refreshSite = useCallback(() => api('/site').then(setSite).catch(() => setSite((s) => s || FALLBACK_SITE)), [])
  useEffect(() => { refreshSite() }, [refreshSite])

  useEffect(() => {
    if (!tokenStore.get()) { setReady(true); return }
    api('/auth/me').then(setUser).catch(() => tokenStore.set(null)).finally(() => setReady(true))
  }, [])

  useEffect(() => {
    const onPop = () => setPath(window.location.pathname)
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])

  const navigate = useCallback((to) => {
    if (to !== window.location.pathname) window.history.pushState({}, '', to)
    setPath(window.location.pathname)
    window.scrollTo(0, 0)
  }, [])

  const signIn = useCallback((token, u) => { tokenStore.set(token); setUser(u) }, [])
  const signOut = useCallback(() => { tokenStore.set(null); setUser(null) }, [])

  const value = useMemo(
    () => ({ user, ready, signIn, signOut, toast, notify, modal, setModal, site, refreshSite, path, navigate }),
    [user, ready, signIn, signOut, toast, notify, modal, site, refreshSite, path, navigate]
  )
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

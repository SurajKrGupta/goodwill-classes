import { useEffect, useRef, useState } from 'react'
import { useApp } from './state.jsx'

const MORE = [
  ['Paid Test Series', 'tests', 'tests', 'series'],
  ['Free Weekly Test', 'tests', 'tests', 'quiz'],
  ["Previous Years' Papers", 'resources', 'resources', 'pyq'],
  ['Books', 'resources', 'resources', 'books'],
  ['New Vacancy', 'jobs'],
  ['Blogs', 'resources', 'resources', 'blogs'],
  ['PDF Class Notes', 'resources', 'resources', 'notes'],
  ['Syllabus', 'resources', 'resources', 'syllabus'],
  ['Create Test', 'tests', 'tests', 'create'],
  ['Quiz', 'tests', 'tests', 'quiz'],
  ['Time Table', 'live'],
  ['Score & Rank Calculator', 'tests', 'tests', 'calc'],
  ['Join Us', 'contact'],
]

export default function Header({ go }) {
  const { user, setModal, site, navigate } = useApp()
  const [open, setOpen] = useState(false)
  const [more, setMore] = useState(false)
  const moreRef = useRef()

  useEffect(() => {
    const close = (e) => { if (moreRef.current && !moreRef.current.contains(e.target)) setMore(false) }
    const esc = (e) => { if (e.key === 'Escape') setMore(false) }
    document.addEventListener('click', close)
    document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('click', close); document.removeEventListener('keydown', esc) }
  }, [])

  const nav = (id, group, tab) => (e) => { e.preventDefault(); setOpen(false); setMore(false); go(id, group, tab) }
  const toggleTheme = () => {
    const r = document.documentElement
    const cur = r.getAttribute('data-theme')
    const dark = cur ? cur === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches
    r.setAttribute('data-theme', dark ? 'light' : 'dark')
  }

  return (
    <header className="hdr">
      <div className="wrap">
        <a className="brand" href="#top" onClick={nav('top')} aria-label="Home">
          <span className="brand-mark" aria-hidden="true" /><span className="brand-text">{site?.brand?.name || 'GOODWILL CLASSES'}</span>
        </a>
        <nav className={'nav' + (open ? ' open' : '')} id="nav" aria-label="Main">
          <a href="#top" onClick={nav('top')}>Home</a>
          <a href="#courses" onClick={nav('courses')}>Paid Classes</a>
          <a href="#live" onClick={nav('live')}>Live</a>
          <a href="#free" onClick={nav('free')}>Free Courses</a>
          <a href="#tests" onClick={nav('tests', 'tests', 'quiz')}>Tests</a>
          <a href="#jobs" onClick={nav('jobs')}>Job Alerts</a>
          <div className="more" ref={moreRef}>
            <button className="nl" type="button" aria-expanded={more} aria-controls="morePanel" onClick={(e) => { e.stopPropagation(); setMore((m) => !m) }}>More ▾</button>
            {more && (
              <div className="more-panel" id="morePanel">
                {MORE.map(([label, id, group, tab]) => (
                  <a key={label} href={'#' + id} onClick={nav(id, group, tab)}>{label}</a>
                ))}
              </div>
            )}
          </div>
        </nav>
        <div className="hdr-actions">
          <button className="icon-btn" type="button" aria-label="Toggle light or dark theme" title="Toggle theme" onClick={toggleTheme}>
            <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth="2" /><path d="M12 3a9 9 0 0 0 0 18z" fill="currentColor" /></svg>
          </button>
          {user ? (
            <>
              {user.role === 'admin' && <a className="btn ghost sm hide-sm" href="/admin" onClick={(e) => { e.preventDefault(); navigate('/admin') }}>Admin panel</a>}
              {user.role === 'student' && <a className="btn ghost sm hide-sm" href="/dashboard" onClick={(e) => { e.preventDefault(); navigate('/dashboard') }}>My dashboard</a>}
              <button className="btn sm user-chip" type="button" onClick={() => setModal({ type: 'account' })}>Hi, {user.name.split(' ')[0]}</button>
            </>
          ) : (
            <>
              <button className="btn ghost sm hide-sm" type="button" onClick={() => setModal({ type: 'auth', mode: 'signin' })}>Sign in</button>
              <button className="btn sm" type="button" onClick={() => setModal({ type: 'auth', mode: 'signup' })}>Sign up</button>
            </>
          )}
          <button className="icon-btn burger" type="button" aria-label="Open menu" aria-expanded={open} aria-controls="nav" onClick={() => setOpen((o) => !o)}>☰</button>
        </div>
      </div>
    </header>
  )
}

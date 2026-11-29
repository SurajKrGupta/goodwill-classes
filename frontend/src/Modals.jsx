import { useEffect, useRef, useState } from 'react'
import { api, inr } from './api.js'
import { Async, useGet } from './hooks.jsx'
import { useApp } from './state.jsx'

function Shell({ children, label }) {
  const { setModal } = useApp()
  const ref = useRef()
  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') setModal(null) }
    document.addEventListener('keydown', onKey)
    ref.current?.focus()
    return () => document.removeEventListener('keydown', onKey)
  }, [setModal])
  return (
    <div className="ov" onMouseDown={(e) => { if (e.target === e.currentTarget) setModal(null) }}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={label} tabIndex={-1} ref={ref}>
        <button className="icon-btn x" type="button" aria-label="Close" onClick={() => setModal(null)}>✕</button>
        {children}
      </div>
    </div>
  )
}

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function AuthModal({ mode: initial, then }) {
  const { signIn, setModal, notify } = useApp()
  const [mode, setMode] = useState(initial)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const up = mode === 'signup'

  async function submit(e) {
    e.preventDefault()
    setErr('')
    if (up && !name.trim()) return setErr('Enter your name.')
    if (!EMAIL.test(email.trim())) return setErr('Enter a valid email address.')
    if (!password) return setErr('Enter your password.')
    if (up && (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password))) return setErr('Password must be at least 8 characters with a letter and a number.')
    setBusy(true)
    try {
      const r = await api(up ? '/auth/register' : '/auth/login', { method: 'POST', body: up ? { name, email: email.trim(), password } : { email: email.trim(), password } })
      signIn(r.token, r.user)
      notify(up ? `Welcome, ${r.user.name.split(' ')[0]}. Your account is ready.` : `Welcome back, ${r.user.name.split(' ')[0]}.`)
      setModal(then || null)
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }

  return (
    <Shell label={up ? 'Create your account' : 'Sign in'}>
      <h3 style={{ fontSize: '1.4rem', marginBottom: 6 }}>{up ? 'Create your account' : 'Welcome back'}</h3>
      <p style={{ color: 'var(--muted)', marginBottom: 18 }}>{then ? 'Sign in to enrol in this batch. ' : ''}{up ? 'Sign up with your email and a password.' : 'Sign in with your email and password.'}</p>
      <form className="form" onSubmit={submit} noValidate>
        {up && <label className="f" htmlFor="an">Full name<input id="an" type="text" autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} /></label>}
        <label className="f" htmlFor="ae">Email<input id="ae" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
        <label className="f" htmlFor="apw">Password
          <input id="apw" type={show ? 'text' : 'password'} autoComplete={up ? 'new-password' : 'current-password'} value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <label className="show-pw"><input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} /> Show password</label>
        {up && <p className="hint">At least 8 characters, with a letter and a number.</p>}
        <p className="err" role="alert">{err}</p>
        <button className="btn" type="submit" disabled={busy}>{busy ? 'Please wait…' : up ? 'Create account' : 'Sign in'}</button>
        <button type="button" className="btn ghost sm" onClick={() => { setMode(up ? 'signin' : 'signup'); setErr('') }}>
          {up ? 'I already have an account' : 'Create a new account'}
        </button>
      </form>
    </Shell>
  )
}

function CourseModal({ id }) {
  const { user, setModal, notify } = useApp()
  const course = useGet(`/courses/${id}`)
  const [done, setDone] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  async function enrol() {
    if (!user) return setModal({ type: 'auth', mode: 'signup', then: { type: 'course', id } })
    setBusy(true); setErr('')
    try {
      setDone(await api(`/courses/${id}/enroll`, { method: 'POST', body: { payment_method: 'demo' } }))
      notify('Enrolled. Demo payment recorded.')
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }

  return (
    <Shell label="Batch details">
      <Async state={course}>
        {(c) => (
          <>
            <span className="tag">{c.category}</span>
            <h3 style={{ fontSize: '1.4rem', margin: '10px 0 8px' }}>{c.title}</h3>
            <p style={{ color: 'var(--muted)' }}>{c.description}</p>
            <div className="meta" style={{ margin: '14px 0' }}><span>{c.language}</span><span>{c.start_label}</span><span>{c.hours} hours</span></div>
            <ul>{c.features.map((f) => <li key={f}>{f}</li>)}</ul>
            <div className="price-row" style={{ margin: '18px 0' }}><span className="price">{inr(c.price)}</span><span className="strike">{inr(c.mrp)}</span></div>
            {done ? (
              <div className="ok-box" role="status" data-testid="enrolled">You are enrolled in <b>{done.course_title}</b>. Amount recorded: {inr(done.amount)} (demo payment, no money was taken).</div>
            ) : (
              <>
                <p className="err" role="alert">{err}</p>
                <button className="btn" type="button" disabled={busy} onClick={enrol}>{busy ? 'Enrolling…' : 'Enrol now'}</button>
              </>
            )}
          </>
        )}
      </Async>
    </Shell>
  )
}

function ChangePassword() {
  const { signIn, notify } = useApp()
  const [open, setOpen] = useState(false)
  const [cur, setCur] = useState('')
  const [next, setNext] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setErr('')
    if (!cur) return setErr('Enter your current password.')
    if (next.length < 8 || !/[A-Za-z]/.test(next) || !/\d/.test(next)) return setErr('New password must be at least 8 characters with a letter and a number.')
    setBusy(true)
    try {
      const r = await api('/auth/change-password', { method: 'POST', body: { current_password: cur, new_password: next } })
      signIn(r.token, r.user)  // other devices are signed out; this one stays in
      setCur(''); setNext(''); setOpen(false)
      notify('Password changed. Other devices were signed out.')
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }

  if (!open) return <button className="btn ghost sm" type="button" onClick={() => setOpen(true)}>Change password</button>
  return (
    <form className="form" onSubmit={submit} noValidate aria-label="Change password" style={{ margin: '12px 0' }}>
      <label className="f" htmlFor="cpw-cur">Current password<input id="cpw-cur" type="password" autoComplete="current-password" value={cur} onChange={(e) => setCur(e.target.value)} /></label>
      <label className="f" htmlFor="cpw-new">New password<input id="cpw-new" type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} /></label>
      <p className="err" role="alert">{err}</p>
      <div style={{ display: 'flex', gap: 8 }}>
        <button className="btn sm" type="submit" disabled={busy}>Save password</button>
        <button className="btn ghost sm" type="button" onClick={() => setOpen(false)}>Cancel</button>
      </div>
    </form>
  )
}

function AccountModal() {
  const { user, signOut, setModal, notify, navigate } = useApp()
  const go = (to) => (e) => { e.preventDefault(); setModal(null); navigate(to) }
  return (
    <Shell label="My account">
      <h3 style={{ fontSize: '1.4rem' }}>{user.name}</h3>
      <p className="hint mono" style={{ marginBottom: 6 }}>{user.email}</p>
      <p style={{ marginBottom: 16 }}><span className={'tag' + (user.role === 'admin' ? ' ok' : '')} data-testid="role-badge">{user.role === 'admin' ? 'Admin' : 'Student'}</span></p>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 16 }}>
        {user.role === 'admin'
          ? <a className="btn sm" href="/admin" onClick={go('/admin')}>Open admin panel</a>
          : <a className="btn sm" href="/dashboard" onClick={go('/dashboard')}>Open my dashboard</a>}
        <ChangePassword />
      </div>
      <button className="btn ghost" type="button" onClick={() => { signOut(); setModal(null); navigate('/'); notify('You are signed out.') }}>Sign out</button>
    </Shell>
  )
}

export function Modals() {
  const { modal, user } = useApp()
  if (!modal) return null
  if (modal.type === 'auth') return <AuthModal key={modal.mode} mode={modal.mode} then={modal.then} />
  if (modal.type === 'course') return <CourseModal key={modal.id} id={modal.id} />
  if (modal.type === 'account' && user) return <AccountModal />
  return null
}

import { useState } from 'react'
import { api } from './api.js'
import { useApp } from './state.jsx'

export function Contact() {
  const { notify, site } = useApp()
  const c = site.contact
  const [f, setF] = useState({ name: '', phone: '', email: '', message: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }))

  async function submit(e) {
    e.preventDefault()
    if (!f.name.trim()) return setErr('Enter your name.')
    if (f.phone.replace(/\D/g, '').length < 10) return setErr('Enter a phone number with at least 10 digits.')
    if (!f.message.trim()) return setErr('Tell us how we can help.')
    setErr(''); setBusy(true)
    try {
      await api('/contact', { method: 'POST', body: { name: f.name, phone: f.phone, email: f.email, message: f.message } })
      setF({ name: '', phone: '', email: '', message: '' })
      notify('Thanks. We received your message and will call you back.')
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }

  return (
    <section className="sec alt" id="contact">
      <div className="wrap two">
        <div>
          <span className="eyebrow">Contact &amp; join us</span>
          <h2>{c.heading}</h2>
          <p style={{ color: 'var(--muted)', marginTop: 12, maxWidth: '48ch' }}>{c.blurb}</p>
          <ul style={{ listStyle: 'none', padding: 0, margin: '22px 0 0', display: 'grid', gap: 8 }}>
            <li>Email: <span className="sel mono">{c.email}</span></li>
            <li>Phone: <span className="sel mono">{c.phone}</span></li>
          </ul>
        </div>
        <form className="form" onSubmit={submit} noValidate aria-label="Contact form">
          <label className="f" htmlFor="cn">Name<input id="cn" type="text" autoComplete="name" value={f.name} onChange={set('name')} /></label>
          <div className="row2">
            <label className="f" htmlFor="cp">Phone number<input id="cp" type="tel" inputMode="tel" autoComplete="tel" value={f.phone} onChange={set('phone')} /></label>
            <label className="f" htmlFor="ce">Email<input id="ce" type="email" autoComplete="email" value={f.email} onChange={set('email')} /></label>
          </div>
          <label className="f" htmlFor="cm">How can we help you?
            <textarea id="cm" maxLength={120} value={f.message} onChange={set('message')} />
            <span className="counter">{f.message.length}/120</span>
          </label>
          <p className="err" role="alert" data-testid="contact-error">{err}</p>
          <button className="btn" type="submit" disabled={busy}>{busy ? 'Sending…' : 'Send message'}</button>
        </form>
      </div>
    </section>
  )
}

export function Footer() {
  const { notify, site } = useApp()
  const soon = (m) => (e) => { e.preventDefault(); notify(m) }
  return (
    <footer className="foot">
      <div className="wrap">
        <div className="foot-grid">
          <div>
            <a className="brand" href="#top"><span className="brand-mark" aria-hidden="true" /><span className="brand-text">{site.brand.name}</span></a>
            <p style={{ color: 'var(--muted)', marginTop: 14, maxWidth: '34ch' }}>{site.footer.tagline}</p>
          </div>
          <div><h3>Follow us</h3><ul>
            {[['youtube', 'YouTube'], ['instagram', 'Instagram'], ['telegram', 'Telegram'], ['facebook', 'Facebook']].filter(([k]) => site.social[k]).map(([k, label]) => (
              <li key={k}><a href={site.social[k]} target="_blank" rel="noopener noreferrer">{label}</a></li>
            ))}
          </ul></div>
          <div><h3>Legal</h3><ul>
            <li><a href="#contact" onClick={soon('Terms page is not part of this demo.')}>Terms &amp; Conditions</a></li>
            <li><a href="#contact" onClick={soon('Privacy page is not part of this demo.')}>Privacy Policy</a></li>
            <li><a href="#contact" onClick={soon('Refund page is not part of this demo.')}>Refunds &amp; Cancellation</a></li>
          </ul></div>
          <div><h3>Get the app</h3><ul>
            {['Google Play', 'App Store', 'Windows'].map((s) => <li key={s}><button className="btn ghost sm" type="button" onClick={() => notify('App links are not connected in this demo.')}>{s}</button></li>)}
          </ul></div>
        </div>
        <div className="copy"><span>{site.footer.copyright}</span></div>
      </div>
    </footer>
  )
}

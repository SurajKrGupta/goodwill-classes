import { useState } from 'react'
import { useApp } from './state.jsx'

export default function Hero({ go }) {
  const { site } = useApp()
  const h = site.hero
  const at = h.highlight ? h.headline.indexOf(h.highlight) : -1
  const before = at < 0 ? h.headline : h.headline.slice(0, at)
  const after = at < 0 ? null : h.headline.slice(at + h.highlight.length)
  const [sel, setSel] = useState([1, null, 3, null, 0])
  const marked = sel.filter((v) => v !== null).length
  const toggle = (q, o) => setSel((s) => s.map((v, i) => (i === q ? (v === o ? null : o) : v)))

  return (
    <section className="hero">
      <div className="wrap hero-grid">
        <div>
          <span className="eyebrow">{h.eyebrow}</span>
          <h1>{before}{after !== null && <em>{h.highlight}</em>}{after}</h1>
          <p className="lede">{h.lede}</p>
          <div className="cta-row">
            <a className="btn" href="#courses" onClick={(e) => { e.preventDefault(); go('courses') }}>{h.primary_cta}</a>
            <a className="btn ghost" href="#tests" onClick={(e) => { e.preventDefault(); go('tests', 'tests', 'quiz') }}>{h.secondary_cta}</a>
          </div>
          <ul className="facts">{h.facts.map((f) => <li key={f}>{f}</li>)}</ul>
        </div>
        <div className="omr" aria-label="Sample answer sheet">
          <div className="omr-top"><span>Mock Test 07</span><span>Answer sheet</span></div>
          {sel.map((v, q) => (
            <div className="omr-row" key={q}>
              <span className="omr-q">{String(q + 1).padStart(2, '0')}</span>
              {'ABCD'.split('').map((l, o) => (
                <button key={l} type="button" className={'bub' + (q === 2 ? ' review' : '')} aria-pressed={v === o} aria-label={`Question ${q + 1}, option ${l}`} onClick={() => toggle(q, o)}>{l}</button>
              ))}
            </div>
          ))}
          <div className="omr-foot"><span data-testid="omr-count">{marked} of 5 marked</span><span>+2 correct · −0.5 wrong</span></div>
          <div className="omr-foot" style={{ borderTop: 0, paddingTop: 0, marginTop: 6 }}><span>Tap a bubble to mark it, tap again to clear. Row 03 is flagged for review.</span></div>
        </div>
      </div>
    </section>
  )
}

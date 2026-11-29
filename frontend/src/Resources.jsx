import { useState } from 'react'
import { inr } from './api.js'
import { Async, useGet } from './hooks.jsx'
import { useApp } from './state.jsx'

const TABS = [['pyq', "Previous Years' Papers"], ['notes', 'PDF Class Notes'], ['syllabus', 'Syllabus'], ['books', 'Books'], ['blogs', 'Blogs']]

function List({ kind }) {
  const { notify } = useApp()
  const data = useGet(`/resources/${kind}`)
  const demo = (m) => () => notify(m)
  return (
    <Async state={data}>
      {(rows) => {
        if (kind === 'pyq') return (
          <div className="tbl-wrap"><table><thead><tr><th>Exam</th><th>Year</th><th>Paper</th><th>Questions</th><th></th></tr></thead>
            <tbody>{rows.map((r) => <tr key={r.id}><td><b>{r.exam}</b></td><td className="mono">{r.year}</td><td>{r.paper}</td><td className="mono">{r.questions}</td>
              <td><button className="btn ghost sm" type="button" onClick={demo('Demo only: PDFs are not connected.')}>Download</button></td></tr>)}</tbody></table></div>
        )
        if (kind === 'syllabus') return (
          <div>{rows.map((r, i) => <details key={r.id} open={i === 0}><summary>{r.exam}</summary><ul>{r.subjects.map((s) => <li key={s}>{s}</li>)}</ul></details>)}</div>
        )
        return (
          <div className="grid">
            {rows.map((r) => (
              <article className="card" key={r.id}>
                <span className="tag">{kind === 'blogs' ? 'Blog' : r.subject}</span>
                <h3>{r.title}</h3>
                {kind === 'notes' && <div className="meta"><span className="mono">{r.pages} pages</span><span>PDF</span></div>}
                {kind === 'blogs' && <div className="meta"><span>{new Date(r.published + 'T00:00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}</span><span>{r.read}</span></div>}
                {kind === 'books' && <div className="price-row"><span className="price">{inr(r.price)}</span></div>}
                <div className="card-actions">
                  {kind === 'books' ? (<><button className="btn ghost sm" type="button" onClick={demo('Demo only: shop is not connected.')}>Read demo</button><button className="btn sm" type="button" onClick={demo('Demo only: shop is not connected.')}>Buy</button></>)
                    : kind === 'blogs' ? <button className="btn ghost sm" type="button" onClick={demo('Demo only: blog pages are not connected.')}>Read</button>
                    : <button className="btn ghost sm" type="button" onClick={demo('Demo only: PDFs are not connected.')}>Download</button>}
                </div>
              </article>
            ))}
          </div>
        )
      }}
    </Async>
  )
}

export function Resources({ tab, setTab }) {
  return (
    <section className="sec alt" id="resources">
      <div className="wrap">
        <div className="sec-head"><div><span className="eyebrow">Study material</span><h2>Papers, notes, syllabus and books</h2></div></div>
        <div className="tabs" role="tablist" aria-label="Study material">
          {TABS.map(([k, l]) => <button key={k} className="tab" role="tab" type="button" aria-selected={tab === k} onClick={() => setTab(k)}>{l}</button>)}
        </div>
        <List key={tab} kind={tab} />
        <p className="note">Sample listings for this demo. Downloads and purchases are not connected.</p>
      </div>
    </section>
  )
}

const fmtDate = (iso) => new Date(iso + 'T00:00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })

export function Jobs() {
  const cats = useGet('/job-categories')
  const [cat, setCat] = useState('All')
  const jobs = useGet(`/jobs?category=${encodeURIComponent(cat)}`)
  const label = (j) => (j.status === 'closed' ? 'Closed' : j.days_left === 0 ? 'Closes today' : j.status === 'closing' ? `Closing in ${j.days_left} days` : 'Open')
  const cls = { open: 'open', closing: 'soon', closed: 'closed' }
  return (
    <section className="sec" id="jobs">
      <div className="wrap">
        <div className="sec-head">
          <div><span className="eyebrow">Job alerts &amp; new vacancy</span><h2>Forms closing soon</h2><p>Last dates are flagged so you never miss a form.</p></div>
          <div className="chips" role="group" aria-label="Filter vacancies">
            {(cats.data || ['All']).map((c) => <button key={c} className="chip" type="button" aria-pressed={c === cat} onClick={() => setCat(c)}>{c}</button>)}
          </div>
        </div>
        <Async state={jobs}>
          {(rows) => (
            <div className="tbl-wrap"><table><thead><tr><th>Organisation</th><th>Post</th><th>Type</th><th>Last date</th><th>Status</th></tr></thead>
              <tbody data-testid="jobs-body">{rows.map((j) => (
                <tr key={j.id}><td><b>{j.organisation}</b></td><td>{j.post}</td><td>{j.category}</td><td className="mono">{fmtDate(j.last_date)}</td>
                  <td><span className={'st ' + cls[j.status]}>{label(j)}</span></td></tr>
              ))}</tbody></table></div>
          )}
        </Async>
        <p className="note">Sample listings with dates generated for this demo. Always confirm on the official notification before applying.</p>
      </div>
    </section>
  )
}

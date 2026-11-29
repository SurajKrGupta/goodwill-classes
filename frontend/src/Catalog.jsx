import { useEffect, useState } from 'react'
import { inr } from './api.js'
import { Async, useGet } from './hooks.jsx'
import { useApp } from './state.jsx'

export function Courses() {
  const { setModal } = useApp()
  const cats = useGet('/categories')
  const [cat, setCat] = useState('All')
  const courses = useGet(`/courses?category=${encodeURIComponent(cat)}`)
  const chips = ['All', ...(cats.data || [])]

  return (
    <section className="sec alt" id="courses">
      <div className="wrap">
        <div className="sec-head">
          <div><span className="eyebrow">Paid classes</span><h2>Batches for every exam</h2><p>Pick an exam family to filter. Every batch includes live classes, recordings, notes and a test series.</p></div>
        </div>
        <div className="chips" role="group" aria-label="Filter batches by exam">
          {chips.map((c) => <button key={c} type="button" className="chip" aria-pressed={c === cat} onClick={() => setCat(c)}>{c}</button>)}
        </div>
        <div style={{ marginTop: 22 }}>
          <Async state={courses}>
            {(list) => (
              <div className="grid" data-testid="course-grid">
                {list.map((c) => (
                  <article className="card" key={c.id}>
                    <span className="tag">{c.category}</span>
                    <h3>{c.title}</h3>
                    <div className="meta"><span>{c.language}</span><span>{c.start_label}</span><span>{c.hours} hrs</span></div>
                    <div className="price-row"><span className="price">{inr(c.price)}</span><span className="strike">{inr(c.mrp)}</span></div>
                    <div className="card-actions"><button className="btn sm" type="button" onClick={() => setModal({ type: 'course', id: c.id })}>View details</button></div>
                  </article>
                ))}
              </div>
            )}
          </Async>
        </div>
      </div>
    </section>
  )
}

const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']

function istNow() {
  const parts = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(new Date())
  const get = (t) => parts.find((p) => p.type === t).value
  return { day: DAYS.indexOf(get('weekday')), minutes: (+get('hour') % 24) * 60 + +get('minute') }
}
const toMin = (hhmm) => { const [h, m] = hhmm.split(':').map(Number); return h * 60 + m }

export function Timetable() {
  const [now] = useState(istNow)
  const [day, setDay] = useState(now.day)
  const rows = useGet(`/timetable?day=${day}`)

  return (
    <section className="sec" id="live">
      <div className="wrap">
        <div className="sec-head">
          <div><span className="eyebrow">Live &amp; time table</span><h2>This week's live classes</h2><p>Classes start on time (IST) and every session is recorded for later.</p></div>
        </div>
        <div className="tabs" role="tablist" aria-label="Day of week">
          {DAYS.map((d, i) => (
            <button key={d} className="tab" role="tab" type="button" aria-selected={i === day} onClick={() => setDay(i)}>{d}{i === now.day ? ' · Today' : ''}</button>
          ))}
        </div>
        <Async state={rows}>
          {(list) => {
            let nextShown = false
            return (
              <div className="tt" data-testid="timetable">
                {list.map((r) => {
                  let badge = null
                  if (day === now.day) {
                    const s = toMin(r.start), e = s + 90
                    if (now.minutes >= s && now.minutes < e) badge = <span className="tag live">Live now</span>
                    else if (now.minutes < s && !nextShown) { badge = <span className="tag ok">Next up</span>; nextShown = true }
                    else if (now.minutes >= e) badge = <span className="tag">Recording soon</span>
                  }
                  return (
                    <div className="tt-row" key={r.id}>
                      <span className="tt-time">{r.start} – {r.end}</span>
                      <span className="tt-sub">{r.subject}<small>{r.topic} · {r.batch}</small></span>
                      {badge}
                    </div>
                  )
                })}
              </div>
            )
          }}
        </Async>
      </div>
    </section>
  )
}

export function FreeCourses() {
  const { notify } = useApp()
  const free = useGet('/resources/free')
  return (
    <section className="sec alt" id="free">
      <div className="wrap">
        <div className="sec-head">
          <div><span className="eyebrow">Free courses</span><h2>Start without paying</h2><p>Foundation classes that open every exam. No sign-up needed to watch.</p></div>
        </div>
        <Async state={free}>
          {(list) => (
            <div className="grid">
              {list.map((f) => (
                <article className="card" key={f.id}>
                  <span className="tag">{f.subject}</span>
                  <h3>{f.title}</h3>
                  <p style={{ color: 'var(--muted)' }}>{f.blurb}</p>
                  <div className="meta"><span>{f.lessons} lessons</span><span>Free</span></div>
                  <div className="card-actions"><button className="btn ghost sm" type="button" onClick={() => notify('Demo only: video player is not connected.')}>Watch free</button></div>
                </article>
              ))}
            </div>
          )}
        </Async>
      </div>
    </section>
  )
}

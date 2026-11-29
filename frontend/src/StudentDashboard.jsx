import { Async, useGet } from './hooks.jsx'
import { inr } from './api.js'
import { useApp } from './state.jsx'

export default function StudentDashboard() {
  const { user, ready, setModal, navigate } = useApp()
  const data = useGet(user ? '/me/dashboard' : null)

  if (!ready) return <p className="skeleton wrap" role="status">Loading…</p>
  if (!user) {
    return (
      <main className="wrap gate">
        <h1>My dashboard</h1>
        <p>Sign in to see your batches and this week's classes.</p>
        <button className="btn" type="button" onClick={() => setModal({ type: 'auth', mode: 'signin' })}>Sign in</button>
      </main>
    )
  }

  return (
    <main className="wrap dash" id="top">
      <span className="eyebrow">Student dashboard</span>
      <h1>Welcome, {user.name.split(' ')[0]}</h1>
      <Async state={data}>
        {(d) => (
          <>
            <section aria-labelledby="my-batches-h">
              <h2 id="my-batches-h">My batches</h2>
              {d.enrollments.length === 0 ? (
                <div className="empty" data-testid="no-batches">
                  <p>You have not enrolled in a batch yet. Pick one to see its live classes here.</p>
                  <a className="btn" href="/" onClick={(e) => { e.preventDefault(); navigate('/') }}>Browse batches</a>
                </div>
              ) : (
                <div className="grid" data-testid="my-batches">
                  {d.enrollments.map((e) => (
                    <article className="card" key={e.id}>
                      <span className="tag">{e.category}</span>
                      <h3>{e.title}</h3>
                      <div className="meta"><span>{e.start_label}</span><span>{e.hours} hrs</span><span className="mono">{inr(e.amount)} paid</span></div>
                    </article>
                  ))}
                </div>
              )}
            </section>

            <section aria-labelledby="week-h">
              <h2 id="week-h">Your classes this week</h2>
              <div className="week" data-testid="week">
                {d.week.map((day, i) => (
                  <div className="day" key={day.date}>
                    <h3>{i === 0 ? 'Today' : day.label} <small className="mono">{new Date(day.date + 'T00:00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}</small></h3>
                    {day.entries.length === 0 ? <p className="hint">No classes.</p> : day.entries.map((e) => (
                      <div className="tt-row compact" key={e.id}>
                        <span className="tt-time">{e.start} – {e.end}</span>
                        <span className="tt-sub">{e.subject}<small>{e.topic} · {e.batch}</small></span>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            </section>

            <section aria-labelledby="att-h">
              <h2 id="att-h">Recent quiz attempts</h2>
              {d.attempts.length === 0 ? <p className="hint" data-testid="no-attempts">No attempts yet. Take the free quiz from the home page.</p> : (
                <ul className="acct-list" data-testid="my-attempts">
                  {d.attempts.map((a) => <li key={a.id}><span>{a.right} right · {a.wrong} wrong · {a.skipped} skipped</span><span className="mono">{a.score}</span></li>)}
                </ul>
              )}
            </section>
          </>
        )}
      </Async>
    </main>
  )
}

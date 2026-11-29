import { useCallback, useEffect, useRef, useState } from 'react'
import { api, inr } from './api.js'
import { Async, useDebouncedPost, useGet } from './hooks.jsx'
import { useApp } from './state.jsx'

const fmtT = (s) => String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0')

/* ---------------- Quiz ---------------- */
function QuizRun({ info, onRestart }) {
  const [i, setI] = useState(0)
  const [ans, setAns] = useState({})
  const [left, setLeft] = useState(info.duration_seconds)
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const ansRef = useRef(ans)
  ansRef.current = ans
  const sent = useRef(false)

  const submit = useCallback(async () => {
    if (sent.current) return
    sent.current = true
    setBusy(true); setErr('')
    try {
      const answers = info.questions.map((q) => ({ question_id: q.id, option: ansRef.current[q.id] ?? null }))
      setResult(await api('/quiz/submit', { method: 'POST', body: { answers } }))
    } catch (e) {
      sent.current = false
      setErr(e.message)
    } finally { setBusy(false) }
  }, [info])

  useEffect(() => {
    if (result) return
    const t = setInterval(() => setLeft((l) => l - 1), 1000)
    return () => clearInterval(t)
  }, [result])
  useEffect(() => { if (left <= 0) submit() }, [left, submit])

  if (result) {
    return (
      <div className="qbox result" data-testid="quiz-result">
        <div>
          <span className="eyebrow">Result</span>
          <div className="score-big"><span data-testid="quiz-score">{result.score.toFixed(1)}</span><span style={{ fontSize: '1.2rem', color: 'var(--muted)', fontWeight: 500 }}> / {result.max_score}</span></div>
        </div>
        <div className="stats">
          <div className="stat"><b>{result.right}</b><span>Correct (+{result.right * info.plus})</span></div>
          <div className="stat"><b>{result.wrong}</b><span>Wrong (−{result.wrong * info.minus})</span></div>
          <div className="stat"><b>{result.skipped}</b><span>Skipped</span></div>
          <div className="stat"><b>{result.accuracy}%</b><span>Accuracy</span></div>
        </div>
        <p className="hint">{result.saved_to_account ? 'This attempt is saved to your account.' : 'Sign in before you start to keep your attempts.'}</p>
        <div className="review">
          {result.review.map((r, n) => (
            <div className="rv" key={r.question_id}>
              <b>Q{n + 1}. {r.text}</b>
              <p>Your answer: {r.chosen === null ? 'Skipped' : r.options[r.chosen]}{r.is_correct ? ' ✓' : ''}</p>
              <p>Correct answer: {r.options[r.correct]}</p>
              <p className="e">{r.explanation}</p>
            </div>
          ))}
        </div>
        <div><button className="btn" type="button" onClick={onRestart}>Try again</button></div>
      </div>
    )
  }

  const q = info.questions[i]
  const last = i === info.questions.length - 1
  return (
    <div className="quiz">
      <div className="qbox">
        <div className="qhead"><span>Question {i + 1} of {info.questions.length}</span><span>+{info.plus} / −{info.minus}</span></div>
        <p className="qtext">{q.text}</p>
        <div className="opts">
          {q.options.map((o, n) => (
            <button key={n} className="opt" type="button" aria-pressed={ans[q.id] === n} onClick={() => setAns((a) => ({ ...a, [q.id]: n }))}>
              <span className="l">{'ABCDEF'[n]}</span><span>{o}</span>
            </button>
          ))}
        </div>
        <p className="err" role="alert">{err}</p>
        <div className="qnav">
          <button className="btn ghost" type="button" disabled={i === 0} onClick={() => setI(i - 1)}>Previous</button>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button className="btn ghost" type="button" onClick={() => setAns((a) => { const c = { ...a }; delete c[q.id]; return c })}>Clear</button>
            {last
              ? <button className="btn" type="button" disabled={busy} onClick={submit}>Submit test</button>
              : <button className="btn" type="button" onClick={() => setI(i + 1)}>Save and next</button>}
          </div>
        </div>
      </div>
      <aside className="side">
        <span className="eyebrow" style={{ margin: 0 }}>Time left</span>
        <div className="timer" data-testid="quiz-timer">{fmtT(Math.max(left, 0))}</div>
        <div className="palette">
          {info.questions.map((x, n) => (
            <button key={x.id} type="button" className={'pn' + (ans[x.id] !== undefined ? ' done' : '') + (n === i ? ' cur' : '')} aria-label={`Go to question ${n + 1}`} onClick={() => setI(n)}>{n + 1}</button>
          ))}
        </div>
        <button className="btn ghost sm" type="button" style={{ width: '100%' }} disabled={busy} onClick={submit}>Submit now</button>
        <p className="note" style={{ marginTop: 12 }}>Free weekly test runs every Sunday at 10:00.</p>
      </aside>
    </div>
  )
}

function Quiz() {
  const info = useGet('/quiz')
  const [run, setRun] = useState(0)
  return <Async state={info}>{(d) => <QuizRun key={run} info={d} onRestart={() => setRun((r) => r + 1)} />}</Async>
}

/* ---------------- Score & rank ---------------- */
const PRESETS = [
  ['100,2,0.5', 'SSC style: 100 questions, +2 / −0.5'],
  ['100,1,0.33', 'Railway style: 100 questions, +1 / −0.33'],
  ['100,1,0.25', 'Bank prelims style: 100 questions, +1 / −0.25'],
  ['custom', 'Custom pattern'],
]

function Calc() {
  const [f, setF] = useState({ preset: '100,2,0.5', total: '100', mark: '2', neg: '0.5', right: '62', wrong: '14', mean: '95', sd: '28', pool: '150000' })
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value, ...(['total', 'mark', 'neg'].includes(k) ? { preset: 'custom' } : {}) }))
  const onPreset = (e) => {
    const v = e.target.value
    setF((s) => (v === 'custom' ? { ...s, preset: v } : { ...s, preset: v, ...Object.fromEntries(['total', 'mark', 'neg'].map((k, n) => [k, v.split(',')[n]])) }))
  }
  const nums = Object.fromEntries(['total', 'mark', 'neg', 'right', 'wrong', 'mean', 'sd', 'pool'].map((k) => [k, f[k] === '' ? NaN : Number(f[k])]))
  const complete = Object.values(nums).every((v) => Number.isFinite(v))
  const res = useDebouncedPost('/tools/rank', nums, complete)
  const out = res.data
  const msg = !complete ? 'Fill in every field to see your result.' : res.error

  const field = (id, label, extra = {}) => (
    <label className="f" htmlFor={id}>{label}<input id={id} type="number" value={f[id.replace('c', '').toLowerCase()]} onChange={set(id.replace('c', '').toLowerCase())} {...extra} /></label>
  )

  return (
    <div className="two">
      <form className="form" onSubmit={(e) => e.preventDefault()} noValidate>
        <label className="f" htmlFor="preset">Exam pattern
          <select id="preset" value={f.preset} onChange={onPreset}>{PRESETS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        </label>
        <div className="row2">
          {field('cTotal', 'Total questions', { min: 1 })}
          {field('cMark', 'Marks per correct', { min: 0, step: 0.25 })}
          {field('cNeg', 'Negative per wrong', { min: 0, step: 0.01 })}
        </div>
        <div className="row2">
          {field('cRight', 'Correct answers', { min: 0 })}
          {field('cWrong', 'Wrong answers', { min: 0 })}
        </div>
        <div className="row2">
          {field('cMean', 'Average score of all candidates', { step: 0.5 })}
          {field('cSd', 'Spread (standard deviation)', { min: 1, step: 0.5 })}
          {field('cPool', 'Number of candidates', { min: 1 })}
        </div>
        <p className="err" role="alert" data-testid="calc-error">{msg}</p>
      </form>
      <div className="out" aria-live="polite" data-testid="calc-out">
        {out && !msg ? (
          <>
            <span className="eyebrow">Your result</span>
            <div className="score-big"><span data-testid="calc-score">{out.score.toFixed(2)}</span><span style={{ fontSize: '1.1rem', color: 'var(--muted)', fontWeight: 500 }}> / {out.max_score}</span></div>
            <div className="stats" style={{ marginTop: 18 }}>
              <div className="stat"><b>{out.accuracy.toFixed(1)}%</b><span>Accuracy</span></div>
              <div className="stat"><b>{out.attempted}</b><span>Attempted</span></div>
              <div className="stat"><b>{out.negative_loss.toFixed(2)}</b><span>Lost to negatives</span></div>
              <div className="stat"><b>{out.percentile.toFixed(1)}</b><span>Percentile</span></div>
            </div>
            <p style={{ marginTop: 18 }}>Estimated rank: <b className="mono" data-testid="calc-rank">{out.rank.toLocaleString('en-IN')}</b> of {nums.pool.toLocaleString('en-IN')}</p>
          </>
        ) : <p style={{ color: 'var(--muted)' }}>Your result will appear here.</p>}
      </div>
      <p className="note" style={{ gridColumn: '1 / -1' }}>Rank is an estimate that assumes scores follow a bell curve around the average you enter. Patterns shown are typical; check your exam notification for the exact scheme.</p>
    </div>
  )
}

/* ---------------- Create test ---------------- */
function Create({ goQuiz }) {
  const subjects = useGet('/tools/subjects')
  const [picked, setPicked] = useState(null)
  const [count, setCount] = useState(50)
  const [scheme, setScheme] = useState('1,0.25')
  const [pace, setPace] = useState(45)

  useEffect(() => { if (subjects.data && picked === null) setPicked(subjects.data.slice(0, 4)) }, [subjects.data, picked])
  const [mark, neg] = scheme.split(',').map(Number)
  const chosen = picked || []
  const res = useDebouncedPost('/tools/blueprint', { subjects: chosen, count, mark, neg, seconds_per_question: pace }, chosen.length > 0)
  const toggle = (s) => setPicked((p) => (p.includes(s) ? p.filter((x) => x !== s) : [...p, s]))
  const msg = picked && chosen.length === 0 ? 'Choose at least one subject.' : res.error

  return (
    <div className="two">
      <form className="form" onSubmit={(e) => e.preventDefault()} noValidate>
        <div>
          <b style={{ fontWeight: 600 }}>Subjects</b>
          <div className="checks" style={{ marginTop: 8 }}>
            {(subjects.data || []).map((s) => (
              <label key={s}><input type="checkbox" checked={chosen.includes(s)} onChange={() => toggle(s)} />{s}</label>
            ))}
          </div>
        </div>
        <label className="f" htmlFor="qCount">Number of questions: <span className="mono" data-testid="q-count">{count}</span>
          <input id="qCount" type="range" min="10" max="100" step="5" value={count} onChange={(e) => setCount(+e.target.value)} />
        </label>
        <label className="f" htmlFor="scheme">Marking scheme
          <select id="scheme" value={scheme} onChange={(e) => setScheme(e.target.value)}>
            <option value="1,0.25">+1 correct, −0.25 wrong</option>
            <option value="2,0.5">+2 correct, −0.5 wrong</option>
            <option value="1,0.33">+1 correct, −0.33 wrong</option>
            <option value="1,0">+1 correct, no negative marking</option>
          </select>
        </label>
        <label className="f" htmlFor="pace">Pace
          <select id="pace" value={pace} onChange={(e) => setPace(+e.target.value)}>
            <option value="30">Fast: 30 seconds per question</option>
            <option value="45">Exam pace: 45 seconds per question</option>
            <option value="72">Relaxed: 72 seconds per question</option>
          </select>
        </label>
        <p className="err" role="alert">{msg}</p>
      </form>
      <div className="out" aria-live="polite" data-testid="blueprint">
        {res.data && !msg ? (
          <>
            <span className="eyebrow">Test blueprint</span>
            <h3 style={{ fontSize: '1.3rem' }}>{res.data.count} questions · {res.data.minutes} minutes</h3>
            <div className="bp">
              {res.data.distribution.map((d) => <div key={d.subject}><span>{d.subject}</span><b className="mono">{d.questions} Q</b></div>)}
              <div><span>Maximum marks</span><b className="mono">{res.data.max_marks}</b></div>
              <div><span>Per wrong answer</span><b className="mono">−{res.data.neg}</b></div>
            </div>
            <button className="btn" type="button" onClick={goQuiz}>Start the sample quiz</button>
            <p className="note">The demo runs a short built-in quiz. A full question bank would feed your custom paper.</p>
          </>
        ) : <p style={{ color: 'var(--muted)' }}>Your test blueprint will appear here.</p>}
      </div>
    </div>
  )
}

/* ---------------- Series ---------------- */
function Series() {
  const { notify } = useApp()
  const s = useGet('/resources/series')
  return (
    <Async state={s}>
      {(list) => (
        <>
          <div className="grid">
            {list.map((x) => (
              <article className="card" key={x.id}>
                <span className="tag">Test series</span>
                <h3>{x.title}</h3>
                <p style={{ color: 'var(--muted)' }}>{x.blurb}</p>
                <div className="price-row"><span className="price">{inr(x.price)}</span></div>
                <div className="card-actions"><button className="btn sm" type="button" onClick={() => notify('Demo only: payments are not connected.')}>Buy pack</button></div>
              </article>
            ))}
          </div>
          <p className="note">Sample packs and prices for this demo.</p>
        </>
      )}
    </Async>
  )
}

const TABS = [['quiz', 'Quiz'], ['calc', 'Score & Rank'], ['create', 'Create Test'], ['series', 'Test Series']]

export function TestZone({ tab, setTab }) {
  return (
    <section className="sec" id="tests">
      <div className="wrap">
        <div className="sec-head">
          <div><span className="eyebrow">Test zone</span><h2>Practice like the real paper</h2><p>Take a timed quiz, work out your score and rank, or design a test of your own.</p></div>
        </div>
        <div className="tabs" role="tablist" aria-label="Test tools">
          {TABS.map(([k, l]) => <button key={k} className="tab" role="tab" type="button" aria-selected={tab === k} onClick={() => setTab(k)}>{l}</button>)}
        </div>
        {tab === 'quiz' && <Quiz />}
        {tab === 'calc' && <Calc />}
        {tab === 'create' && <Create goQuiz={() => setTab('quiz')} />}
        {tab === 'series' && <Series />}
      </div>
    </section>
  )
}

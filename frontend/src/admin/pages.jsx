import { useCallback, useEffect, useState } from 'react'
import { api, inr } from '../api.js'
import { Async, useGet } from '../hooks.jsx'
import { useApp } from '../state.jsx'
import { Crud, FieldInput, FormModal } from './Crud.jsx'

const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
const fmt = (iso) => new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

/* ---------------- dashboard ---------------- */
export function DashboardPage() {
  const s = useGet('/admin/stats')
  return (
    <Async state={s}>
      {(d) => {
        const maxE = Math.max(1, ...d.top_courses.map((c) => c.enrollments))
        const maxD = Math.max(1, ...d.last_7_days.map((x) => Math.max(x.signups, x.enrollments)))
        const tiles = [
          ['Students', d.students], ['Enrolments', d.enrollments], ['Revenue', inr(d.revenue)], ['Published batches', `${d.courses_published} / ${d.courses_total}`],
          ['Quiz attempts', d.quiz_attempts], ['New messages', d.unhandled_messages],
        ]
        return (
          <div className="adm-dash">
            <div className="tiles" data-testid="stat-tiles">
              {tiles.map(([k, v]) => <div className="tile" key={k}><span>{k}</span><b className="mono" data-testid={`stat-${k.toLowerCase().replace(/\s+/g, '-')}`}>{v}</b></div>)}
            </div>
            <div className="two">
              <section className="out">
                <h3>Top batches</h3>
                {d.top_courses.map((c) => (
                  <div className="bar-row" key={c.title}>
                    <span className="bar-label">{c.title}</span>
                    <span className="bar"><i style={{ width: `${(c.enrollments / maxE) * 100}%` }} /></span>
                    <span className="mono">{c.enrollments}</span>
                  </div>
                ))}
              </section>
              <section className="out">
                <h3>Last 7 days</h3>
                <div className="tbl-wrap"><table><thead><tr><th>Date</th><th>New students</th><th>Enrolments</th></tr></thead>
                  <tbody>{d.last_7_days.map((x) => (
                    <tr key={x.date}><td className="mono">{new Date(x.date + 'T00:00:00').toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' })}</td>
                      <td><span className="bar sm"><i style={{ width: `${(x.signups / maxD) * 100}%` }} /></span> <span className="mono">{x.signups}</span></td>
                      <td><span className="bar sm alt"><i style={{ width: `${(x.enrollments / maxD) * 100}%` }} /></span> <span className="mono">{x.enrollments}</span></td></tr>
                  ))}</tbody></table></div>
              </section>
            </div>
          </div>
        )
      }}
    </Async>
  )
}

/* ---------------- website content ---------------- */
const SITE_FIELDS = {
  brand: [{ name: 'name', label: 'Site name', help: 'Shown in the header, footer and browser tab.' }],
  hero: [
    { name: 'eyebrow', label: 'Small line above the headline' },
    { name: 'headline', label: 'Headline' },
    { name: 'highlight', label: 'Highlighted word', help: 'Must appear in the headline. Leave empty for no highlight.' },
    { name: 'lede', label: 'Intro text', type: 'textarea' },
    { name: 'primary_cta', label: 'Main button text' },
    { name: 'secondary_cta', label: 'Second button text' },
    { name: 'facts', label: 'Key points', type: 'lines', help: 'One per line, up to 6.' },
  ],
  contact: [
    { name: 'heading', label: 'Contact heading' },
    { name: 'blurb', label: 'Contact text', type: 'textarea' },
    { name: 'email', label: 'Support email', type: 'email' },
    { name: 'phone', label: 'Support phone' },
  ],
  footer: [{ name: 'tagline', label: 'Footer text', type: 'textarea', rows: 2 }, { name: 'copyright', label: 'Copyright line' }],
  social: ['youtube', 'instagram', 'telegram', 'facebook'].map((n) => ({ name: n, label: n[0].toUpperCase() + n.slice(1) + ' link', help: 'Full link starting with https://. Leave empty to hide.' })),
  announcement: [
    { name: 'enabled', label: 'Show the announcement banner at the top of the site', type: 'checkbox' },
    { name: 'text', label: 'Banner text' },
  ],
}
const SECTION_TITLES = { brand: 'Site name', hero: 'Home page top section', contact: 'Contact section', footer: 'Footer', social: 'Social links', announcement: 'Announcement banner' }

function toSiteForm(site) {
  const f = {}
  for (const [sec, fields] of Object.entries(SITE_FIELDS)) {
    f[sec] = {}
    for (const fld of fields) f[sec][fld.name] = fld.type === 'lines' ? (site[sec][fld.name] || []).join('\n') : site[sec][fld.name]
  }
  return f
}

export function SitePage() {
  const { site, refreshSite, notify } = useApp()
  const [form, setForm] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { if (site && !form) setForm(toSiteForm(site)) }, [site, form])
  if (!form) return <p className="skeleton" role="status">Loading…</p>

  async function save(e) {
    e.preventDefault()
    setBusy(true); setErr('')
    const body = {}
    for (const [sec, fields] of Object.entries(SITE_FIELDS)) {
      body[sec] = {}
      for (const f of fields) {
        const v = form[sec][f.name]
        body[sec][f.name] = f.type === 'lines' ? v.split('\n').map((x) => x.trim()).filter(Boolean) : f.type === 'checkbox' ? !!v : typeof v === 'string' ? v.trim() : v
      }
    }
    try {
      await api('/admin/site', { method: 'PUT', body })
      await refreshSite()
      notify('Website content saved. Students see it now.')
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }

  return (
    <form className="site-form" onSubmit={save} noValidate aria-label="Website content">
      {Object.entries(SITE_FIELDS).map(([sec, fields]) => (
        <fieldset key={sec} className="out">
          <legend>{SECTION_TITLES[sec]}</legend>
          <div className="form">
            {fields.map((f) => <FieldInput key={f.name} f={{ ...f, name: `${sec}-${f.name}` }} value={form[sec][f.name]} onChange={(v) => setForm((s) => ({ ...s, [sec]: { ...s[sec], [f.name]: v } }))} />)}
          </div>
        </fieldset>
      ))}
      <p className="err" role="alert">{err}</p>
      <div className="adm-bar sticky-save">
        <a className="btn ghost" href="/" target="_blank" rel="noopener noreferrer">View site</a>
        <button className="btn" type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</button>
      </div>
    </form>
  )
}

/* ---------------- batches ---------------- */
export function BatchesPage() {
  return (
    <Crud noun="Batch" base="/admin/courses" intro="Batches students can enrol in. Unpublished batches are hidden from students but kept for those already enrolled."
      columns={[
        { label: 'Batch', key: 'title' }, { label: 'Category', key: 'category' }, { label: 'Price', render: (r) => <span className="mono">{inr(r.price)}</span> },
        { label: 'Status', render: (r) => <span className={'st ' + (r.published ? 'open' : 'closed')}>{r.published ? 'Published' : 'Draft'}</span> },
        { label: 'Students', render: (r) => <span className="mono">{r.enrollments}</span> },
      ]}
      fields={[
        { name: 'title', label: 'Batch name' }, { name: 'category', label: 'Exam category', help: 'Students filter batches by this, e.g. SSC, Railway.' },
        { name: 'price', label: 'Selling price (₹)', type: 'number' }, { name: 'mrp', label: 'MRP (₹)', type: 'number', help: 'Shown struck through. Not lower than the selling price.' },
        { name: 'language', label: 'Medium' }, { name: 'start_label', label: 'Start date text', help: 'For example: Starts 1 Dec' },
        { name: 'hours', label: 'Total hours', type: 'number', min: 1 },
        { name: 'description', label: 'Description', type: 'textarea' },
        { name: 'features', label: 'What is included', type: 'lines' },
        { name: 'published', label: 'Published', type: 'checkbox', help: 'Students can see and join it.' },
      ]}
      blank={{ published: true, language: 'Hindi', start_label: 'Starts soon', hours: 100 }}
      toForm={(r) => ({ ...r, features: r.features.join('\n') })} />
  )
}

/* ---------------- timetable ---------------- */
export function TimetablePage() {
  const courses = useGet('/admin/courses')
  const batchOpts = [{ value: '', label: 'All batches' }, ...(courses.data || []).map((c) => ({ value: c.id, label: c.title }))]
  if (courses.loading) return <p className="skeleton" role="status">Loading…</p>
  return (
    <Crud noun="Class" base="/admin/timetable" intro="Weekly live classes. A class for one batch only shows to students enrolled in it; 'All batches' shows to everyone."
      columns={[
        { label: 'Day', render: (r) => DAYS[r.weekday] }, { label: 'Time', render: (r) => <span className="mono">{r.start} – {r.end}</span> },
        { label: 'Subject', key: 'subject' }, { label: 'Topic', key: 'topic' }, { label: 'Batch', key: 'batch' },
      ]}
      fields={[
        { name: 'weekday', label: 'Day', type: 'select', numeric: true, options: DAYS.map((d, i) => ({ value: i, label: d })) },
        { name: 'start', label: 'Start time (IST)', type: 'time' },
        { name: 'duration_min', label: 'Length (minutes)', type: 'number', min: 15, step: 5 },
        { name: 'subject', label: 'Subject' }, { name: 'topic', label: 'Topic' },
        { name: 'course_id', label: 'Batch', type: 'select', numeric: true, nullable: true },
      ]}
      options={{ course_id: batchOpts }}
      blank={{ weekday: 1, start: '09:00', duration_min: 90, course_id: '' }}
      toForm={(r) => ({ ...r, course_id: r.course_id ?? '' })} />
  )
}

/* ---------------- resources ---------------- */
const RES = {
  free: { label: 'Free courses', noun: 'Free course', columns: [{ label: 'Title', key: 'title' }, { label: 'Subject', key: 'subject' }, { label: 'Lessons', key: 'lessons' }],
    fields: [{ name: 'title', label: 'Title' }, { name: 'subject', label: 'Subject' }, { name: 'blurb', label: 'Short description' }, { name: 'lessons', label: 'Number of lessons', type: 'number', min: 1 }], blank: { lessons: 10 } },
  series: { label: 'Test series', noun: 'Test pack', columns: [{ label: 'Title', key: 'title' }, { label: 'About', key: 'blurb' }, { label: 'Price', render: (r) => inr(r.price) }],
    fields: [{ name: 'title', label: 'Title' }, { name: 'blurb', label: 'Short description' }, { name: 'price', label: 'Price (₹)', type: 'number' }], blank: { price: 299 } },
  pyq: { label: "Previous years' papers", noun: 'Paper', columns: [{ label: 'Exam', key: 'exam' }, { label: 'Year', key: 'year' }, { label: 'Paper', key: 'paper' }, { label: 'Questions', key: 'questions' }],
    fields: [{ name: 'exam', label: 'Exam' }, { name: 'year', label: 'Year', type: 'number', min: 1990 }, { name: 'paper', label: 'Paper or shift' }, { name: 'questions', label: 'Number of questions', type: 'number', min: 1 }], blank: { year: new Date().getFullYear(), questions: 100 } },
  notes: { label: 'PDF notes', noun: 'Note', columns: [{ label: 'Title', key: 'title' }, { label: 'Subject', key: 'subject' }, { label: 'Pages', key: 'pages' }],
    fields: [{ name: 'title', label: 'Title' }, { name: 'subject', label: 'Subject' }, { name: 'pages', label: 'Pages', type: 'number', min: 1 }], blank: { pages: 10 } },
  syllabus: { label: 'Syllabus', noun: 'Syllabus', columns: [{ label: 'Exam', key: 'exam' }, { label: 'Subjects', render: (r) => r.subjects.join(', ') }],
    fields: [{ name: 'exam', label: 'Exam' }, { name: 'subjects', label: 'Subjects', type: 'lines' }], blank: {}, toForm: (r) => ({ ...r, subjects: r.subjects.join('\n') }) },
  books: { label: 'Books', noun: 'Book', columns: [{ label: 'Title', key: 'title' }, { label: 'Subject', key: 'subject' }, { label: 'Price', render: (r) => inr(r.price) }],
    fields: [{ name: 'title', label: 'Title' }, { name: 'subject', label: 'Subject' }, { name: 'price', label: 'Price (₹)', type: 'number' }], blank: { price: 199 } },
  blogs: { label: 'Blogs', noun: 'Blog post', columns: [{ label: 'Title', key: 'title' }, { label: 'Published', key: 'published' }, { label: 'Length', key: 'read' }],
    fields: [{ name: 'title', label: 'Title' }, { name: 'read', label: 'Reading time', help: 'For example: 5 min read' }, { name: 'published', label: 'Publish date', type: 'date' }],
    blank: { read: '5 min read', published: new Date().toISOString().slice(0, 10) } },
}

export function ResourcesPage() {
  const [kind, setKind] = useState('free')
  const r = RES[kind]
  return (
    <div>
      <div className="tabs" role="tablist" aria-label="Resource type">
        {Object.entries(RES).map(([k, v]) => <button key={k} className="tab" role="tab" type="button" aria-selected={kind === k} onClick={() => setKind(k)}>{v.label}</button>)}
      </div>
      <Crud key={kind} noun={r.noun} base={`/admin/resources/${kind}`} columns={r.columns} fields={r.fields} blank={r.blank} toForm={r.toForm} />
    </div>
  )
}

/* ---------------- jobs ---------------- */
export function JobsPage() {
  return (
    <Crud noun="Job alert" base="/admin/jobs" intro="Vacancies shown on the site. Status (open, closing soon, closed) follows the last date automatically."
      columns={[{ label: 'Organisation', key: 'organisation' }, { label: 'Post', key: 'post' }, { label: 'Type', key: 'category' }, { label: 'Last date', render: (r) => <span className="mono">{r.last_date}</span> }]}
      fields={[{ name: 'organisation', label: 'Organisation' }, { name: 'post', label: 'Post' }, { name: 'category', label: 'Type', help: 'For example: SSC, Railway, Banking.' }, { name: 'last_date', label: 'Last date', type: 'date' }]}
      blank={{}} />
  )
}

/* ---------------- quiz questions ---------------- */
export function QuestionsPage() {
  return (
    <Crud noun="Question" base="/admin/questions" intro="The free quiz uses every question here. Marks follow the +2 / −0.5 scheme."
      columns={[{ label: 'Question', key: 'text' }, { label: 'Subject', key: 'subject' }, { label: 'Answer', render: (r) => <span className="mono">{'ABCDEF'[r.answer]}</span> }]}
      fields={[
        { name: 'subject', label: 'Subject' }, { name: 'text', label: 'Question', type: 'textarea' },
        { name: 'options', label: 'Options', type: 'lines', rows: 5, help: 'One per line, 2 to 6 options.' },
        { name: 'answer', label: 'Correct option number', type: 'number', min: 1, help: '1 is the first option, 2 the second, and so on.' },
        { name: 'explanation', label: 'Explanation', type: 'textarea' },
      ]}
      blank={{ answer: 1 }}
      toForm={(r) => ({ ...r, options: r.options.join('\n'), answer: r.answer + 1 })}
      toApi={(b) => ({ ...b, answer: typeof b.answer === 'number' ? b.answer - 1 : b.answer })} />
  )
}

/* ---------------- messages ---------------- */
export function MessagesPage() {
  const { notify } = useApp()
  const [rows, setRows] = useState(null)
  const [err, setErr] = useState('')
  const [confirm, setConfirm] = useState(null)
  const load = useCallback(() => api('/admin/messages').then(setRows).catch((e) => setErr(e.message)), [])
  useEffect(() => { load() }, [load])

  const act = async (fn, msg) => { try { await fn(); setErr(''); setConfirm(null); notify(msg); load() } catch (e) { setErr(e.message) } }
  if (!rows) return <p className="skeleton" role="status">Loading…</p>
  if (!rows.length) return <p className="empty">No messages yet. Messages sent from the contact form on the site appear here.</p>
  return (
    <div className="msgs" data-testid="messages">
      {err && <p className="err" role="alert">{err}</p>}
      {rows.map((m) => (
        <article className={'card msg' + (m.handled ? ' done' : '')} key={m.id}>
          <div className="msg-head"><b>{m.name}</b><span className={'st ' + (m.handled ? 'closed' : 'soon')}>{m.handled ? 'Handled' : 'New'}</span><span className="hint mono">{fmt(m.created_at + 'Z')}</span></div>
          <p>{m.message}</p>
          <p className="hint mono">{m.phone}{m.email ? ` · ${m.email}` : ''}</p>
          <div className="card-actions">
            <button className="btn ghost sm" type="button" onClick={() => act(() => api(`/admin/messages/${m.id}`, { method: 'PATCH', body: { handled: !m.handled } }), m.handled ? 'Message reopened.' : 'Marked as handled.')}>{m.handled ? 'Reopen' : 'Mark handled'}</button>
            {confirm === m.id
              ? <><button className="btn sm danger" type="button" onClick={() => act(() => api(`/admin/messages/${m.id}`, { method: 'DELETE' }), 'Message deleted.')}>Yes, delete</button><button className="btn ghost sm" type="button" onClick={() => setConfirm(null)}>Keep</button></>
              : <button className="btn ghost sm" type="button" onClick={() => setConfirm(m.id)}>Delete</button>}
          </div>
        </article>
      ))}
    </div>
  )
}

/* ---------------- students and admins ---------------- */
const USER_FIELDS = [
  { name: 'name', label: 'Full name' }, { name: 'email', label: 'Email', type: 'email' },
  { name: 'password', label: 'Temporary password', type: 'password', help: 'At least 8 characters, with a letter and a number. Ask them to change it after signing in.' },
  { name: 'role', label: 'Account type', type: 'select', options: [{ value: 'student', label: 'Student' }, { value: 'admin', label: 'Admin' }] },
]

export function UsersPage() {
  const { user: me, notify } = useApp()
  const [rows, setRows] = useState(null)
  const [err, setErr] = useState('')
  const [form, setForm] = useState(null)
  const [formErr, setFormErr] = useState('')
  const [busy, setBusy] = useState(false)
  const load = useCallback(() => api('/admin/users').then(setRows).catch((e) => setErr(e.message)), [])
  useEffect(() => { load() }, [load])

  const patch = async (u, body, msg) => { try { await api(`/admin/users/${u.id}`, { method: 'PATCH', body }); setErr(''); notify(msg); load() } catch (e) { setErr(e.message) } }
  async function create(e) {
    e.preventDefault(); setBusy(true); setFormErr('')
    try { await api('/admin/users', { method: 'POST', body: { ...form, name: form.name.trim(), email: form.email.trim() } }); notify('Account created.'); setForm(null); load() }
    catch (x) { setFormErr(x.message) } finally { setBusy(false) }
  }
  if (!rows) return <p className="skeleton" role="status">Loading…</p>
  return (
    <div>
      <div className="adm-bar"><p className="hint" style={{ margin: 0 }}>Everyone signs in with email and password. Deactivating an account signs the person out straight away.</p>
        <button className="btn sm" type="button" onClick={() => { setFormErr(''); setForm({ role: 'student', name: '', email: '', password: '' }) }}>Add account</button></div>
      {err && <p className="err" role="alert">{err}</p>}
      <div className="tbl-wrap"><table data-testid="users-table">
        <thead><tr><th>Name</th><th>Email</th><th>Type</th><th>Status</th><th>Batches</th><th><span className="sr-only">Actions</span></th></tr></thead>
        <tbody>{rows.map((u) => {
          const self = u.id === me.id
          return (
            <tr key={u.id}>
              <td><b>{u.name}</b>{self && <span className="hint"> (you)</span>}</td><td className="mono">{u.email}</td>
              <td><span className={'st ' + (u.role === 'admin' ? 'open' : 'closed')}>{u.role === 'admin' ? 'Admin' : 'Student'}</span></td>
              <td><span className={'st ' + (u.is_active ? 'open' : 'soon')}>{u.is_active ? 'Active' : 'Deactivated'}</span></td>
              <td className="mono">{u.enrollments}</td>
              <td className="actions">{!self && (<>
                <button className="btn ghost sm" type="button" onClick={() => patch(u, { is_active: !u.is_active }, u.is_active ? 'Account deactivated.' : 'Account reactivated.')}>{u.is_active ? 'Deactivate' : 'Reactivate'}</button>
                <button className="btn ghost sm" type="button" onClick={() => patch(u, { role: u.role === 'admin' ? 'student' : 'admin' }, 'Account type changed.')}>{u.role === 'admin' ? 'Make student' : 'Make admin'}</button>
              </>)}</td>
            </tr>
          )
        })}</tbody></table></div>
      {form && <FormModal title="Add account" fields={USER_FIELDS} form={form} setForm={setForm} onSubmit={create} onClose={() => setForm(null)} busy={busy} error={formErr} submitLabel="Create account" />}
    </div>
  )
}

/* ---------------- enrolments ---------------- */
export function EnrollmentsPage() {
  const rows = useGet('/admin/enrollments')
  return (
    <Async state={rows}>
      {(list) => list.length === 0 ? <p className="empty">No enrolments yet.</p> : (
        <div className="tbl-wrap"><table data-testid="enrollments-table">
          <thead><tr><th>Student</th><th>Email</th><th>Batch</th><th>Amount</th><th>Status</th><th>Date</th></tr></thead>
          <tbody>{list.map((e) => <tr key={e.id}><td><b>{e.student}</b></td><td className="mono">{e.email}</td><td>{e.course_title}</td><td className="mono">{inr(e.amount)}</td><td><span className="st open">{e.status}</span></td><td className="mono">{fmt(e.created_at + 'Z')}</td></tr>)}</tbody></table></div>
      )}
    </Async>
  )
}

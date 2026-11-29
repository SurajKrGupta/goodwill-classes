import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { useApp } from '../state.jsx'

/** One form control, driven by a field definition: {name,label,type,help,rows,numeric,nullable} */
export function FieldInput({ f, value, onChange, options }) {
  const id = `f-${f.name}`
  const v = value ?? ''
  if (f.type === 'checkbox') {
    return (
      <label className="check-row" htmlFor={id}>
        <input id={id} type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} /> {f.label}
        {f.help && <span className="hint"> {f.help}</span>}
      </label>
    )
  }
  let control
  if (f.type === 'textarea' || f.type === 'lines') {
    control = <textarea id={id} rows={f.rows || (f.type === 'lines' ? 4 : 3)} value={v} onChange={(e) => onChange(e.target.value)} />
  } else if (f.type === 'select') {
    control = <select id={id} value={v} onChange={(e) => onChange(e.target.value)}>{(options || f.options || []).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>
  } else {
    control = <input id={id} type={f.type || 'text'} value={v} onChange={(e) => onChange(e.target.value)} {...(f.type === 'number' ? { min: f.min ?? 0, step: f.step ?? 1 } : {})} />
  }
  return (
    <label className="f" htmlFor={id}>{f.label}
      {control}
      {(f.help || f.type === 'lines') && <span className="hint">{f.help || 'One per line.'}</span>}
    </label>
  )
}

export function toPayload(fields, form) {
  const out = {}
  for (const f of fields) {
    const v = form[f.name]
    if (f.type === 'lines') out[f.name] = String(v ?? '').split('\n').map((x) => x.trim()).filter(Boolean)
    else if (f.type === 'checkbox') out[f.name] = !!v
    else if (f.type === 'number' || f.numeric) out[f.name] = v === '' || v == null ? (f.nullable ? null : '') : Number(v)
    else out[f.name] = typeof v === 'string' ? v.trim() : v
  }
  return out
}

export function FormModal({ title, fields, form, setForm, options = {}, onSubmit, onClose, busy, error, submitLabel = 'Save' }) {
  useEffect(() => {
    const k = (e) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', k)
    return () => document.removeEventListener('keydown', k)
  }, [onClose])
  return (
    <div className="ov" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose() }}>
      <div className="modal wide" role="dialog" aria-modal="true" aria-label={title}>
        <button className="icon-btn x" type="button" aria-label="Close" onClick={onClose}>✕</button>
        <h3 style={{ fontSize: '1.3rem', marginBottom: 16 }}>{title}</h3>
        <form className="form" onSubmit={onSubmit} noValidate>
          {fields.map((f) => <FieldInput key={f.name} f={f} value={form[f.name]} options={options[f.name]} onChange={(v) => setForm((s) => ({ ...s, [f.name]: v }))} />)}
          <p className="err" role="alert">{error}</p>
          <div style={{ display: 'flex', gap: 8 }}>
            <button className="btn" type="submit" disabled={busy}>{busy ? 'Saving…' : submitLabel}</button>
            <button className="btn ghost" type="button" onClick={onClose}>Cancel</button>
          </div>
        </form>
      </div>
    </div>
  )
}

/** List + add/edit/delete for one admin resource. `base` is the REST path, e.g. /admin/courses */
export function Crud({ noun, base, columns, fields, blank, toForm, toApi, options, intro }) {
  const { notify } = useApp()
  const [rows, setRows] = useState(null)
  const [error, setError] = useState('')
  const [edit, setEdit] = useState(null)       // {id|null, form}
  const [formErr, setFormErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirm, setConfirm] = useState(null)

  const load = useCallback(() => api(base).then((r) => { setRows(r); setError('') }).catch((e) => setError(e.message)), [base])
  useEffect(() => { load() }, [load])

  async function save(e) {
    e.preventDefault()
    setBusy(true); setFormErr('')
    try {
      let body = toPayload(fields, edit.form)
      if (toApi) body = toApi(body)
      await api(edit.id ? `${base}/${edit.id}` : base, { method: edit.id ? 'PUT' : 'POST', body })
      notify(`${noun} ${edit.id ? 'updated' : 'added'}.`)
      setEdit(null)
      await load()
    } catch (x) { setFormErr(x.message) } finally { setBusy(false) }
  }

  async function remove(id) {
    try {
      await api(`${base}/${id}`, { method: 'DELETE' })
      notify(`${noun} deleted.`)
      setConfirm(null)
      setError('')
      await load()
    } catch (x) { setConfirm(null); setError(x.message) }
  }

  const open = (row) => { setFormErr(''); setEdit(row ? { id: row.id, form: toForm ? toForm(row) : { ...row } } : { id: null, form: { ...blank } }) }

  return (
    <div>
      <div className="adm-bar">
        {intro && <p className="hint" style={{ margin: 0 }}>{intro}</p>}
        <button className="btn sm" type="button" onClick={() => open(null)}>Add {noun.toLowerCase()}</button>
      </div>
      {error && <p className="err" role="alert">{error}</p>}
      {!rows ? <p className="skeleton" role="status">Loading…</p> : rows.length === 0 ? <p className="empty">Nothing here yet. Use "Add {noun.toLowerCase()}" to create the first one.</p> : (
        <div className="tbl-wrap">
          <table data-testid="admin-table">
            <thead><tr>{columns.map((c) => <th key={c.label}>{c.label}</th>)}<th><span className="sr-only">Actions</span></th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  {columns.map((c) => <td key={c.label}>{c.render ? c.render(r) : r[c.key]}</td>)}
                  <td className="actions">
                    {confirm === r.id ? (
                      <>
                        <button className="btn sm danger" type="button" onClick={() => remove(r.id)}>Yes, delete</button>
                        <button className="btn ghost sm" type="button" onClick={() => setConfirm(null)}>Keep</button>
                      </>
                    ) : (
                      <>
                        <button className="btn ghost sm" type="button" onClick={() => open(r)} aria-label={`Edit ${noun.toLowerCase()} ${r.id}`}>Edit</button>
                        <button className="btn ghost sm" type="button" onClick={() => setConfirm(r.id)} aria-label={`Delete ${noun.toLowerCase()} ${r.id}`}>Delete</button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {edit && <FormModal title={`${edit.id ? 'Edit' : 'Add'} ${noun.toLowerCase()}`} fields={fields} form={edit.form} setForm={(fn) => setEdit((s) => ({ ...s, form: typeof fn === 'function' ? fn(s.form) : fn }))}
        options={options} onSubmit={save} onClose={() => setEdit(null)} busy={busy} error={formErr} />}
    </div>
  )
}

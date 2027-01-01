import { useEffect, useState } from 'react'
import Modal from '../Modal.jsx'
import { explain, listBooks, readEntry, saveEntry } from './api.js'

const EMPTY = {
  book: 'general', question_en: '', question_hi: '', answer_en: '', answer_hi: '',
  sanskrit: '', sanskrit_romanised: '', link: '', page: '', verse: '', active: true,
}

/** Empty fields arrive as null; inputs want text. */
const toForm = (entry) => Object.fromEntries(Object.entries(EMPTY).map(([key, blank]) => [key, entry[key] ?? (key === 'book' ? blank : '')]))

/** Edit the entry with this id, or write a new one starting from `initial`. */
export default function EntryEditor({ id, initial, onSaved, onClose }) {
  const [books, setBooks] = useState([])
  const [entry, setEntry] = useState(null) // as stored, for its notes
  const [start, setStart] = useState(id ? null : { ...EMPTY, ...initial })
  const [fields, setFields] = useState(start)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let current = true
    const fail = (failure) => current && setError(explain(failure))
    listBooks().then((next) => current && setBooks(next), fail)
    if (id) {
      readEntry(id).then((stored) => {
        if (!current) return
        const form = toForm(stored)
        setEntry(stored)
        setStart(form)
        setFields(form)
      }, fail)
    }
    return () => {
      current = false
    }
  }, [id])

  function close() {
    const changed = JSON.stringify(fields) !== JSON.stringify(start)
    if (!changed || window.confirm('Discard your changes?')) onClose()
  }

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await saveEntry(id, fields)
      onSaved()
    } catch (failure) {
      setError(explain(failure))
      setBusy(false)
    }
  }

  const bind = (name) => ({
    value: fields[name],
    onChange: (e) => setFields((old) => ({ ...old, [name]: e.target.value })),
  })
  const text = (label, name, extra) => (
    <label>
      {label}
      <input type="text" {...bind(name)} {...extra} />
    </label>
  )
  const area = (label, name, rows, extra) => (
    <label>
      {label}
      <textarea rows={rows} {...bind(name)} {...extra} />
    </label>
  )

  return (
    <Modal title={id ? `Entry ${id}` : 'New entry'} closeLabel="Close" onClose={close} className="editor">
      {!fields && !error && <p className="meta">Loading…</p>}
      {fields && (
        <form className="form" onSubmit={submit}>
          {entry && (
            <p className="meta">
              {entry.imported_as ? `Imported as ${entry.imported_as}. ` : 'Added here. '}
              {entry.edited_at ? 'Edited here: the import leaves it alone.' : 'Once saved, the import leaves it alone.'}
            </p>
          )}
          <label>
            Book
            <select {...bind('book')}>
              {books.map((book) => (
                <option key={book.code} value={book.code}>
                  {book.name}
                </option>
              ))}
            </select>
          </label>
          {area('Question (English)', 'question_en', 2, { required: true })}
          {area('Question (Hindi)', 'question_hi', 2, { lang: 'hi' })}
          {area('Answer (English)', 'answer_en', 6, { required: true })}
          {area('Answer (Hindi)', 'answer_hi', 6, { lang: 'hi' })}
          {area('Sanskrit', 'sanskrit', 3, { lang: 'sa' })}
          {area('Sanskrit in Roman letters', 'sanskrit_romanised', 3)}
          {text('Manuscript link', 'link')}
          <div className="pair">
            {text('Page', 'page')}
            {text('Verse', 'verse')}
          </div>
          <label className="check">
            <input type="checkbox" checked={fields.active} onChange={(e) => setFields((old) => ({ ...old, active: e.target.checked }))} />
            Active (used to answer questions)
          </label>
          {error && (
            <p className="failed" role="alert">
              {error}
            </p>
          )}
          <button type="submit" className="primary" disabled={busy}>
            {busy ? 'Saving…' : 'Save'}
          </button>
        </form>
      )}
      {!fields && error && (
        <p className="failed" role="alert">
          {error}
        </p>
      )}
    </Modal>
  )
}

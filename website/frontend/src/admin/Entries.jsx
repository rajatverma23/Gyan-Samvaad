import { useEffect, useState } from 'react'
import { explain, findEntries, listBooks } from './api.js'
import EntryEditor from './EntryEditor.jsx'

const PAGE_SIZE = 50 // as the server's

/** Search the stored entries, and add or edit them. */
export default function Entries() {
  const [typed, setTyped] = useState('')
  const [filters, setFilters] = useState({ search: '', book: '', show: 'all', offset: 0 })
  const [books, setBooks] = useState([])
  const [found, setFound] = useState(null)
  const [error, setError] = useState(null)
  const [editing, setEditing] = useState(null)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    listBooks().then(setBooks, (failure) => setError(explain(failure)))
  }, [])

  useEffect(() => {
    let current = true
    findEntries(filters).then(
      (next) => current && setFound(next),
      (failure) => current && setError(explain(failure)),
    )
    return () => {
      current = false
    }
  }, [filters, version])

  // A new search or filter starts from its first page
  const filter = (change) => setFilters((old) => ({ ...old, offset: 0, ...change }))

  return (
    <>
      <form
        className="filters"
        role="search"
        onSubmit={(event) => {
          event.preventDefault()
          filter({ search: typed })
        }}
      >
        <input type="search" aria-label="Search questions and answers" placeholder="Search questions and answers" value={typed} onChange={(e) => setTyped(e.target.value)} />
        <button type="submit">Search</button>
        <select aria-label="Book" value={filters.book} onChange={(e) => filter({ book: e.target.value })}>
          <option value="">All books</option>
          {books.map((book) => (
            <option key={book.code} value={book.code}>
              {book.name}
            </option>
          ))}
        </select>
        <select aria-label="Show" value={filters.show} onChange={(e) => filter({ show: e.target.value })}>
          <option value="all">All entries</option>
          <option value="inactive">Inactive only</option>
          <option value="missing_link">Missing link only</option>
        </select>
        <button type="button" className="primary" onClick={() => setEditing({})}>
          Add an entry
        </button>
      </form>
      {error && (
        <p className="failed" role="alert">
          {error}
        </p>
      )}
      {found === null && !error && <p className="meta">Loading…</p>}
      {found && (
        <p className="meta">
          {found.total === 0 ? 'No entries.' : `${filters.offset + 1}–${filters.offset + found.items.length} of ${found.total}`}
        </p>
      )}
      <ul className="entries">
        {found?.items.map((entry) => (
          <li key={entry.id}>
            <button type="button" onClick={() => setEditing({ id: entry.id })}>
              <span>{entry.question_en}</span>
              {entry.question_hi && <span lang="hi">{entry.question_hi}</span>}
              <small>
                #{entry.id} · {books.find((b) => b.code === entry.book)?.name ?? entry.book}
                {!entry.active && <b> · inactive</b>}
                {entry.link_problem && entry.book !== 'general' && <b> · {entry.link_problem}</b>}
                {entry.edited_at && ' · edited here'}
              </small>
            </button>
          </li>
        ))}
      </ul>
      {found && found.total > PAGE_SIZE && (
        <div className="actions">
          <button type="button" disabled={!filters.offset} onClick={() => filter({ offset: filters.offset - PAGE_SIZE })}>
            Previous
          </button>
          <button type="button" disabled={filters.offset + PAGE_SIZE >= found.total} onClick={() => filter({ offset: filters.offset + PAGE_SIZE })}>
            Next
          </button>
        </div>
      )}
      {editing && (
        <EntryEditor
          {...editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            setVersion((v) => v + 1)
          }}
        />
      )}
    </>
  )
}

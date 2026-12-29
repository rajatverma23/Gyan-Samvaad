import { useCallback, useEffect, useState } from 'react'
import { explain, listDownVoted, listUnanswered, markHandled } from './api.js'
import EntryEditor from './EntryEditor.jsx'

const when = (value) => new Date(value).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })
const DEVANAGARI = /[\u0900-\u097F]/
/** A new entry that starts with the question someone asked. */
const fromQuestion = (question) => (DEVANAGARI.test(question) ? { question_hi: question } : { question_en: question })

function Unanswered({ item, onEdit }) {
  return (
    <>
      <p className="meta">
        Asked {item.times === 1 ? 'once' : `${item.times} times`} · last {when(item.last_asked)}
        {item.score !== null && ` · best match ${item.score.toFixed(2)}`}
      </p>
      {item.nearest && (
        <p className="meta">
          {item.refused ? 'The closest entry was judged off-topic. Next closest: ' : 'Closest stored question: '}
          <button type="button" className="text-button" onClick={() => onEdit(item.nearest.id)}>
            {item.nearest.question}
          </button>
        </p>
      )}
    </>
  )
}

function DownVoted({ item }) {
  return (
    <>
      <p className="meta">
        Asked {when(item.asked_at)} · voted {when(item.voted_at)}
        {item.score !== null && ` · match ${item.score.toFixed(2)}`}
        {item.answer_source === 'stored' && ' · stored answer'}
        {item.answer_source === 'none' && ' · nothing found'}
      </p>
      <p className="answer-text" lang={item.language}>
        {item.answer}
      </p>
      {item.comment && <blockquote>{item.comment}</blockquote>}
    </>
  )
}

/** The unanswered or the down-voted questions. */
export default function Review({ kind }) {
  const [showHandled, setShowHandled] = useState(false)
  const [items, setItems] = useState(null)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)
  const [editing, setEditing] = useState(null) // {id} of an entry, or {initial} for a new one
  const [version, setVersion] = useState(0) // bumped to read the list again

  const reload = useCallback(() => setVersion((v) => v + 1), [])

  useEffect(() => {
    let current = true
    const list = kind === 'unanswered' ? listUnanswered : listDownVoted
    list(showHandled).then(
      (next) => current && setItems(next),
      (failure) => current && setError(explain(failure)),
    )
    return () => {
      current = false
    }
  }, [kind, showHandled, version])

  async function handle(item) {
    setError(null)
    setSaved(false)
    try {
      await markHandled(item.message_id, !item.handled)
      reload()
    } catch (failure) {
      setError(explain(failure))
    }
  }

  function edit(target) {
    setSaved(false)
    setEditing(target)
  }

  return (
    <>
      <label className="check">
        <input type="checkbox" checked={showHandled} onChange={(e) => setShowHandled(e.target.checked)} />
        Show handled
      </label>
      {error && (
        <p className="failed" role="alert">
          {error}
        </p>
      )}
      {saved && (
        <p className="meta" role="status">
          Entry saved. Mark the question as handled when you are happy with it.
        </p>
      )}
      {items === null && !error && <p className="meta">Loading…</p>}
      {items?.length === 0 && <p className="meta">Nothing to look at.</p>}
      {items?.map((item) => (
        <section className={`card${item.handled ? ' handled' : ''}`} key={item.message_id} aria-label={item.question}>
          <h2 lang={item.language}>{item.question}</h2>
          {item.searched_as && <p className="meta">Searched as: {item.searched_as}</p>}
          {kind === 'unanswered' ? <Unanswered item={item} onEdit={(id) => edit({ id })} /> : <DownVoted item={item} />}
          <div className="actions">
            {kind === 'downvoted' && item.entry ? (
              <button type="button" onClick={() => edit({ id: item.entry.id })}>
                Edit the entry
              </button>
            ) : (
              <button type="button" onClick={() => edit({ initial: fromQuestion(item.searched_as ?? item.question) })}>
                Add an entry
              </button>
            )}
            <button type="button" onClick={() => handle(item)}>
              {item.handled ? 'Put back' : 'Mark as handled'}
            </button>
          </div>
        </section>
      ))}
      {editing && (
        <EntryEditor
          {...editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            setSaved(true)
            reload()
          }}
        />
      )}
    </>
  )
}

import { useEffect, useRef, useState } from 'react'
import { rateAnswer, removeRating } from './api.js'

const THUMB = 'M7 10v11H3V10h4Zm0 0 4-7a2 2 0 0 1 3 1.7V9h5a2 2 0 0 1 2 2.3l-1.4 8a2 2 0 0 1-2 1.7H7'

function Thumb({ down }) {
  return (
    <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d={THUMB} transform={down ? 'rotate(180 12 12)' : undefined} />
    </svg>
  )
}

/** Thumbs up or down on one answer, with an optional comment. */
export default function Feedback({ t, messageId, feedback, onChange }) {
  const [writing, setWriting] = useState(false) // the comment box
  const [comment, setComment] = useState('')
  const [status, setStatus] = useState(null) // 'saved', 'failed' or none
  const [busy, setBusy] = useState(false)
  const box = useRef(null)

  // The box opens under the answer, which may be at the bottom of the screen
  useEffect(() => {
    if (writing) box.current?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' })
  }, [writing])

  async function save(next) {
    setBusy(true)
    setStatus(null)
    try {
      if (next) await rateAnswer(messageId, next.rating, next.comment)
      else await removeRating(messageId)
      onChange(next)
      return true
    } catch {
      setStatus('failed')
      return false
    } finally {
      setBusy(false)
    }
  }

  async function vote(rating) {
    const next = feedback?.rating === rating ? null : { rating, comment: null }
    if (await save(next)) {
      setWriting(Boolean(next))
      setComment('')
    }
  }

  async function submit(event) {
    event.preventDefault()
    const text = comment.trim() || null
    if (await save({ rating: feedback.rating, comment: text })) {
      setWriting(false)
      if (text) setStatus('saved')
    }
  }

  function edit() {
    setComment(feedback.comment ?? '')
    setStatus(null)
    setWriting(true)
  }

  return (
    <div className="feedback">
      <div className="votes">
        {[1, -1].map((rating) => (
          <button
            key={rating}
            type="button"
            className="icon"
            aria-pressed={feedback?.rating === rating}
            aria-label={rating === 1 ? t.helpful : t.notHelpful}
            title={rating === 1 ? t.helpful : t.notHelpful}
            disabled={busy}
            onClick={() => vote(rating)}
          >
            <Thumb down={rating === -1} />
          </button>
        ))}
        {feedback && !writing && (
          <button type="button" className="text-button" onClick={edit}>
            {feedback.comment ? t.editComment : t.addComment}
          </button>
        )}
      </div>
      {feedback && writing && (
        <form className="comment" onSubmit={submit} ref={box}>
          <label>
            {t.commentLabel}
            <textarea
              rows="3"
              maxLength={1000}
              placeholder={feedback.rating === 1 ? t.commentUp : t.commentDown}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
            />
          </label>
          <div>
            <button type="submit" disabled={busy}>
              {t.saveComment}
            </button>
            <button type="button" className="text-button" onClick={() => setWriting(false)}>
              {t.cancel}
            </button>
          </div>
        </form>
      )}
      {status === 'saved' && (
        <p className="saved" role="status">
          {t.commentSaved}
        </p>
      )}
      {status === 'failed' && (
        <p className="failed" role="alert">
          {t.rateFailed}
        </p>
      )}
    </div>
  )
}

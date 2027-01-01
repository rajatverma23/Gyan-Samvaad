import { openOutside } from './outside.js'
import Feedback from './Feedback.jsx'
import Listen from './Listen.jsx'
import { STRINGS } from './strings.js'

/** The verse and where it comes from. All of it is from the database, none from the model. */
function Source({ reply, t }) {
  const { sanskrit, sanskrit_romanised: romanised, reference } = reply
  if (!sanskrit && !romanised && !reference) return null
  const link = reference?.link?.startsWith('http') ? reference.link : null
  return (
    <figure className="source">
      {sanskrit && (
        <p className="sanskrit" lang="sa">
          {sanskrit}
        </p>
      )}
      {romanised && (
        <p className="romanised" lang="sa-Latn">
          {romanised}
        </p>
      )}
      {reference && (
        <figcaption>
          <cite>{reference.book}</cite>
          {reference.verse && (
            <span>
              {t[reference.verse_label]} {reference.verse}
            </span>
          )}
          {reference.page && (
            <span>
              {t.page} {reference.page}
            </span>
          )}
          {link && (
            <a href={link} target="_blank" rel="noopener noreferrer" onClick={(event) => openOutside(event, link)}>
              {t.manuscript} <span aria-hidden="true">↗</span>
            </a>
          )}
        </figcaption>
      )}
    </figure>
  )
}

/** One answer, labelled in the language it was asked in. */
export default function Answer({ message, isLast, onAsk, onRate, voice }) {
  const t = STRINGS[message.language]
  const { reply } = message
  return (
    <article className={`answer${reply.answered ? '' : ' unanswered'}`} lang={message.language} aria-label={t.answer}>
      <p className="answer-text">{reply.answer}</p>
      {reply.answer_source === 'stored' && <p className="stored">{t.stored}</p>}
      <Source reply={reply} t={t} />
      {voice && (
        <div className="spoken">
          <Listen t={t} messageId={reply.message_id} />
        </div>
      )}
      <Feedback t={t} messageId={reply.message_id} feedback={message.feedback} onChange={(feedback) => onRate(message.id, feedback)} />
      {isLast && reply.suggestion && (
        <div className="suggestion">
          <span>{t.suggestion}</span>
          <button type="button" className="chip" onClick={() => onAsk(reply.suggestion, message.language)}>
            {reply.suggestion}
          </button>
        </div>
      )}
    </article>
  )
}

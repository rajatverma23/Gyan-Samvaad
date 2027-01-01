import { useEffect, useState } from 'react'
import { getMe } from '../api.js'
import { exportUrl } from './api.js'
import Entries from './Entries.jsx'
import Review from './Review.jsx'

const TABS = { unanswered: 'Unanswered', downvoted: 'Down-voted', entries: 'Entries', export: 'Export' }

function Export() {
  const sets = [
    ['entries', 'Entries', 'The stored questions and answers with their references.'],
    ['conversations', 'Conversations', 'Every question asked, with its answer, score and rating, deleted chats included. Who asked is not included.'],
  ]
  return (
    <>
      {sets.map(([what, name, text]) => (
        <section className="card" key={what}>
          <h2>{name}</h2>
          <p className="meta">{text}</p>
          <div className="actions">
            {['csv', 'jsonl'].map((kind) => (
              <a key={kind} className="button" href={exportUrl(what, kind)} download>
                {name} as {kind.toUpperCase()}
              </a>
            ))}
          </div>
        </section>
      ))}
    </>
  )
}

export default function AdminApp() {
  const [me, setMe] = useState(null)
  const [failed, setFailed] = useState(false)
  const [tab, setTab] = useState('unanswered')

  useEffect(() => {
    getMe().then(setMe, () => setFailed(true))
  }, [])

  let body = <p className="meta">Loading…</p>
  if (failed) body = <p className="failed" role="alert">The server cannot be reached.</p>
  else if (me && !me.signed_in) {
    body = (
      <p>
        <a href="/">Sign in on the chat page</a> with an admin account, then come back here.
      </p>
    )
  } else if (me && !me.admin) body = <p>The account {me.email} is not an admin.</p>
  else if (me) {
    body = (
      <>
        <nav className="tabs" aria-label="Sections">
          {Object.entries(TABS).map(([key, name]) => (
            <button key={key} type="button" aria-pressed={tab === key} onClick={() => setTab(key)}>
              {name}
            </button>
          ))}
        </nav>
        {(tab === 'unanswered' || tab === 'downvoted') && <Review key={tab} kind={tab} />}
        {tab === 'entries' && <Entries />}
        {tab === 'export' && <Export />}
      </>
    )
  }

  return (
    <div className="admin">
      <header>
        <h1>Gyan Samvaad · Admin</h1>
        <a href="/">Back to the chat</a>
      </header>
      <main>{body}</main>
    </div>
  )
}

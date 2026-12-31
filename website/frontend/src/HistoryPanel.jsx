import { useCallback, useEffect, useState } from 'react'
import { deleteAllChats, deleteChat, listChats, openChat } from './api.js'
import Modal from './Modal.jsx'

function Confirm({ t, question, onYes, onNo }) {
  return (
    <div className="confirm" role="alertdialog" aria-label={question}>
      <strong>{question}</strong>
      <p>{t.deleteExplained}</p>
      <div>
        <button type="button" className="danger" onClick={onYes}>
          {t.delete}
        </button>
        <button type="button" onClick={onNo}>
          {t.cancel}
        </button>
      </div>
    </div>
  )
}

/** Past chats, newest first. `onDeleted` gets the id of a deleted chat, or null for all. */
export default function HistoryPanel({ t, language, signedIn, onOpen, onDeleted, onClose }) {
  const [chats, setChats] = useState(null)
  const [confirming, setConfirming] = useState(null) // a chat id, or 'all'
  const [failed, setFailed] = useState(false)

  const run = useCallback(async (action) => {
    setFailed(false)
    try {
      await action()
    } catch {
      setFailed(true)
    }
  }, [])

  const reload = useCallback(() => run(async () => setChats(await listChats())), [run])

  useEffect(() => {
    reload()
  }, [reload])

  const open = (id) => run(async () => onOpen(await openChat(id)))

  const remove = (id) =>
    run(async () => {
      await (id === 'all' ? deleteAllChats() : deleteChat(id))
      setConfirming(null)
      onDeleted(id === 'all' ? null : id)
      await reload()
    })

  const date = new Intl.DateTimeFormat(language === 'hi' ? 'hi-IN' : 'en-GB', { dateStyle: 'medium' })

  return (
    <Modal title={t.history} closeLabel={t.close} onClose={onClose} className="drawer">
      {!signedIn && <p className="hint">{t.guestHistory}</p>}
      {failed && (
        <p className="failed" role="alert">
          {t.historyFailed}
        </p>
      )}
      {chats === null && !failed && <p className="hint">{t.loading}</p>}
      {chats?.length === 0 && <p className="hint">{t.noHistory}</p>}
      <ul className="chats">
        {chats?.map((chat) => (
          <li key={chat.id}>
            <div className="chat-row">
              <button type="button" className="chat-title" onClick={() => open(chat.id)}>
                <span lang={chat.language}>{chat.title}</span>
                <small>
                  {date.format(new Date(chat.updated_at))} · {t.questions(chat.questions)}
                </small>
              </button>
              <button type="button" className="icon" aria-label={`${t.deleteChat}: ${chat.title}`} onClick={() => setConfirming(chat.id)}>
                🗑
              </button>
            </div>
            {confirming === chat.id && (
              <Confirm t={t} question={t.confirmOne} onYes={() => remove(chat.id)} onNo={() => setConfirming(null)} />
            )}
          </li>
        ))}
      </ul>
      {chats?.length > 0 &&
        (confirming === 'all' ? (
          <Confirm t={t} question={t.confirmAll} onYes={() => remove('all')} onNo={() => setConfirming(null)} />
        ) : (
          <button type="button" className="quiet" onClick={() => setConfirming('all')}>
            {t.deleteAll}
          </button>
        ))}
    </Modal>
  )
}

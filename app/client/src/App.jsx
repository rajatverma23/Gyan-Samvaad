import { useCallback, useEffect, useRef, useState } from 'react'
import AccountDialog from './AccountDialog.jsx'
import Answer from './Answer.jsx'
import { askQuestion, getMe, lanTest, serverAddress } from './api.js'
import Composer, { MAX_LENGTH } from './Composer.jsx'
import HistoryPanel from './HistoryPanel.jsx'
import ServerScreen from './ServerScreen.jsx'
import { load, save } from './storage.js'
import { STRINGS } from './strings.js'

const LANGUAGES = { en: 'English', hi: 'हिन्दी' }
const SHORT = { en: 'En', hi: 'हि' } // on a narrow phone
const SLOW_AFTER_MS = 4000
// owner: the account the chat on screen belongs to, null for a guest's
const EMPTY_CHAT = { conversationId: null, messages: [], owner: null }
const NOBODY = { signed_in: false, email: null, guest_questions: 0 }

function deviceLanguage() {
  return navigator.language?.startsWith('hi') ? 'hi' : 'en'
}

/** The chat as it was when the app was last closed. A question still in flight is offered again. */
function savedChat() {
  const chat = load('localStorage', 'chat', EMPTY_CHAT)
  return { ...chat, messages: chat.messages.map((m) => (m.pending ? { ...m, pending: false, failed: true } : m)) }
}

function Waiting({ t }) {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS)
    return () => clearTimeout(timer)
  }, [])
  return (
    <p className="waiting">
      <span className="dots" aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
      {slow ? t.writing : t.searching}
    </p>
  )
}

export default function App() {
  const [language, setLanguage] = useState(() => load('localStorage', 'language', null) ?? deviceLanguage())
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || 'light')
  const [chat, setChat] = useState(savedChat)
  const [draft, setDraft] = useState('')
  const [spoken, setSpoken] = useState(false) // the draft has words from the microphone
  const [me, setMe] = useState(null) // not known until the server says
  const [panel, setPanel] = useState(null) // 'history', 'account' or none
  const [server, setServer] = useState(serverAddress) // null until one is chosen
  const [changingServer, setChangingServer] = useState(false)
  const chatNumber = useRef(0) // answers that arrive after "New chat" are dropped
  const nextId = useRef(Date.now())
  const lastQuestion = useRef(null)

  const t = STRINGS[language]
  const { messages } = chat
  const busy = messages.some((m) => m.pending)

  useEffect(() => {
    document.documentElement.lang = language
    save('localStorage', 'language', language)
  }, [language])

  useEffect(() => {
    document.documentElement.dataset.theme = theme
  }, [theme])

  useEffect(() => save('localStorage', 'chat', chat), [chat])

  // The back button (Android) closes what is open over the chat, instead of leaving the app:
  // each panel adds a history entry, and going back closes it
  const overlay = panel !== null || changingServer
  useEffect(() => {
    if (!overlay) return
    window.history.pushState({ overlay: true }, '')
    const back = () => {
      setPanel(null)
      setChangingServer(false)
    }
    window.addEventListener('popstate', back)
    return () => {
      window.removeEventListener('popstate', back)
      if (window.history.state?.overlay) window.history.back() // closed on screen: drop its entry
    }
  }, [overlay])

  const refreshMe = useCallback(async () => {
    if (!serverAddress()) return
    try {
      setMe(await getMe())
    } catch {
      // the chat still works; the next answer asks again
    }
  }, [])

  useEffect(() => {
    refreshMe()
  }, [refreshMe, server])

  // An account's chat must not stay on screen once that account is signed out (shared computers)
  useEffect(() => {
    if (me && chat.owner && chat.owner !== me.email) newChat()
  }, [me, chat.owner])

  // Show each new question at the top, so its answer is read from the start
  useEffect(() => {
    lastQuestion.current?.scrollIntoView?.({ block: 'start', behavior: 'smooth' })
  }, [messages.length, busy])

  async function send(id, question, asked, inputMode) {
    const number = chatNumber.current
    const update = (change, conversationId) =>
      number === chatNumber.current &&
      setChat((old) => ({
        ...old,
        conversationId: conversationId ?? old.conversationId,
        messages: old.messages.map((m) => (m.id === id ? { ...m, ...change } : m)),
      }))
    try {
      const reply = await askQuestion({ question, language: asked, conversationId: chat.conversationId, inputMode })
      update({ pending: false, reply }, reply.conversation_id)
    } catch (error) {
      update({ pending: false, failed: true, tooMany: error.status === 429 })
    }
    refreshMe() // the count of guest questions, or a sign-in that has run out
  }

  function ask(question, asked = language, inputMode = 'typed') {
    if (busy) return
    const id = ++nextId.current
    setChat((old) => ({
      ...old,
      owner: me?.email ?? null,
      messages: [...old.messages, { id, question, language: asked, inputMode, pending: true }],
    }))
    send(id, question, asked, inputMode)
  }

  function retry(message) {
    if (busy) return
    setChat((old) => ({
      ...old,
      messages: old.messages.map((m) => (m.id === message.id ? { ...m, pending: true, failed: false } : m)),
    }))
    send(message.id, message.question, message.language, message.inputMode)
  }

  function type(text) {
    setDraft(text)
    if (!text) setSpoken(false)
  }

  function heard(words) {
    setDraft((old) => (old.trim() ? `${old.trim()} ${words}` : words).slice(0, MAX_LENGTH))
    setSpoken(true)
  }

  function rate(id, feedback) {
    setChat((old) => ({ ...old, messages: old.messages.map((m) => (m.id === id ? { ...m, feedback } : m)) }))
  }

  function newChat() {
    chatNumber.current += 1
    setChat(EMPTY_CHAT)
    type('')
  }

  function showChat({ id, messages: past }) {
    chatNumber.current += 1
    setChat({
      conversationId: id,
      owner: me?.email ?? null,
      messages: past.map(({ question, language, reply, feedback }) => ({ id: ++nextId.current, question, language, reply, feedback })),
    })
    setPanel(null)
  }

  function deleted(conversationId) {
    if (conversationId === null || conversationId === chat.conversationId) newChat()
    refreshMe()
  }

  function signedIn(next, keptGuestChats) {
    // The chat on screen was the guest's: it stays only if it was moved to the account
    if (keptGuestChats) setChat((old) => ({ ...old, owner: next.email }))
    else newChat()
    setMe(next)
    setPanel(null)
  }

  function signedOut() {
    newChat()
    setMe(NOBODY)
    setPanel(null)
    refreshMe()
  }

  function connected(address) {
    // Another server has other accounts and chats: nothing of the old one stays on screen
    if (address !== server) {
      newChat()
      setMe(null)
    }
    setServer(address)
    setChangingServer(false)
  }

  function changeServer() {
    setPanel(null)
    setChangingServer(true)
  }

  function chooseTheme() {
    const next = theme === 'dark' ? 'light' : 'dark'
    setTheme(next)
    try {
      localStorage.setItem('theme', next) // plain text: index.html reads it before React loads
    } catch {
      // nothing to do
    }
  }

  if (!server || changingServer) {
    return (
      <div className="app">
        <ServerScreen
          t={t}
          onConnected={connected}
          onCancel={server ? () => setChangingServer(false) : null}
        />
      </div>
    )
  }

  return (
    <div className="app">
      <header>
        <div className="brand">
          <span className="mark" aria-hidden="true">
            ज्ञ
          </span>
          <div>
            <h1>{language === 'hi' ? 'ज्ञान संवाद' : 'Gyan Samvaad'}</h1>
            <p>{t.tagline}</p>
          </div>
          {lanTest() && <span className="test-build">{t.testBuild}</span>}
        </div>
        <div className="controls">
          <div className="languages" role="group" aria-label={t.languageLabel}>
            {Object.entries(LANGUAGES).map(([code, name]) => (
              <button key={code} type="button" lang={code} aria-pressed={language === code} aria-label={name} onClick={() => setLanguage(code)}>
                <span className="long">{name}</span>
                <span className="short">{SHORT[code]}</span>
              </button>
            ))}
          </div>
          <button type="button" className="icon" onClick={chooseTheme} aria-label={theme === 'dark' ? t.lightTheme : t.darkTheme}>
            {theme === 'dark' ? '☀' : '☾'}
          </button>
          <button type="button" className="icon" onClick={newChat} disabled={!messages.length} aria-label={t.newChat} title={t.newChat}>
            {/* drawn, not a character: not every device has a font with the full-width plus */}
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M12 5v14M5 12h14" />
            </svg>
          </button>
          <button type="button" className="icon" onClick={() => setPanel('history')} aria-label={t.history} title={t.history}>
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2" />
            </svg>
          </button>
          {me && (
            <button
              type="button"
              className={`account${me.signed_in ? ' signed-in' : ''}`}
              onClick={() => setPanel('account')}
              aria-label={me.signed_in ? `${t.account}: ${me.email}` : t.signIn}
              title={me.signed_in ? me.email : t.signIn}
            >
              {me.signed_in ? (
                me.email[0].toUpperCase()
              ) : (
                <>
                  <span className="long">{t.signIn}</span>
                  <svg className="short" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
                    <circle cx="12" cy="8" r="4" />
                    <path d="M4 21a8 8 0 0 1 16 0" />
                  </svg>
                </>
              )}
            </button>
          )}
        </div>
      </header>

      <main>
        {messages.length === 0 ? (
          <section className="welcome">
            <h2>{t.welcomeTitle}</h2>
            <p>{t.welcomeText}</p>
            <h3>{t.examplesLabel}</h3>
            <ul>
              {t.examples.map((example) => (
                <li key={example}>
                  <button type="button" className="chip" onClick={() => ask(example)}>
                    {example}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ) : (
          <div className="thread" role="log" aria-live="polite" aria-label={t.conversation}>
            {messages.map((message, index) => {
              const isLast = index === messages.length - 1
              const words = STRINGS[message.language]
              return (
                <div className="exchange" key={message.id} ref={isLast ? lastQuestion : null}>
                  <p className="question" lang={message.language}>
                    <span className="visually-hidden">{words.you}: </span>
                    {message.question}
                  </p>
                  {message.pending && <Waiting t={words} />}
                  {message.failed && (
                    <p className="failed" role="alert">
                      {message.tooMany ? words.tooMany : words.failed}{' '}
                      <button type="button" onClick={() => retry(message)} disabled={busy}>
                        {words.retry}
                      </button>
                    </p>
                  )}
                  {message.reply && <Answer message={message} isLast={isLast} onAsk={ask} onRate={rate} voice={Boolean(me?.speech)} />}
                </div>
              )
            })}
          </div>
        )}
      </main>

      <footer>
        <Composer
          t={t}
          value={draft}
          onChange={type}
          busy={busy}
          voice={Boolean(me?.speech)}
          language={language}
          onWords={heard}
          onSend={(question) => {
            type('')
            ask(question, language, spoken ? 'voice' : 'typed')
          }}
        />
        <p className="notice">{t.notice}</p>
      </footer>

      {panel === 'history' && (
        <HistoryPanel
          t={t}
          language={language}
          signedIn={Boolean(me?.signed_in)}
          onOpen={showChat}
          onDeleted={deleted}
          onClose={() => setPanel(null)}
        />
      )}
      {panel === 'account' && me && (
        <AccountDialog
          t={t}
          me={me}
          onSignedIn={signedIn}
          onSignedOut={signedOut}
          onGuestCountStale={refreshMe}
          server={server}
          onChangeServer={changeServer}
          onClose={() => setPanel(null)}
        />
      )}
    </div>
  )
}

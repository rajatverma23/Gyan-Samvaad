import { useEffect, useRef, useState } from 'react'
import Answer from './Answer.jsx'
import { askQuestion } from './api.js'
import Composer from './Composer.jsx'
import { load, save } from './storage.js'
import { STRINGS } from './strings.js'

const LANGUAGES = { en: 'English', hi: 'हिन्दी' }
const SLOW_AFTER_MS = 4000
const EMPTY_CHAT = { conversationId: null, messages: [] }

function browserLanguage() {
  return navigator.language?.startsWith('hi') ? 'hi' : 'en'
}

/** The chat as it was before a reload. A question still in flight is offered again. */
function savedChat() {
  const chat = load('sessionStorage', 'chat', EMPTY_CHAT)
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
  const [language, setLanguage] = useState(() => load('localStorage', 'language', null) ?? browserLanguage())
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || 'light')
  const [chat, setChat] = useState(savedChat)
  const [draft, setDraft] = useState('')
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

  useEffect(() => save('sessionStorage', 'chat', chat), [chat])

  // Show each new question at the top, so its answer is read from the start
  useEffect(() => {
    lastQuestion.current?.scrollIntoView?.({ block: 'start', behavior: 'smooth' })
  }, [messages.length, busy])

  async function send(id, question, asked) {
    const number = chatNumber.current
    const update = (change, conversationId) =>
      number === chatNumber.current &&
      setChat((old) => ({
        conversationId: conversationId ?? old.conversationId,
        messages: old.messages.map((m) => (m.id === id ? { ...m, ...change } : m)),
      }))
    try {
      const reply = await askQuestion({ question, language: asked, conversationId: chat.conversationId })
      update({ pending: false, reply }, reply.conversation_id)
    } catch {
      update({ pending: false, failed: true })
    }
  }

  function ask(question, asked = language) {
    if (busy) return
    const id = ++nextId.current
    setChat((old) => ({
      ...old,
      messages: [...old.messages, { id, question, language: asked, pending: true }],
    }))
    send(id, question, asked)
  }

  function retry(message) {
    if (busy) return
    setChat((old) => ({
      ...old,
      messages: old.messages.map((m) => (m.id === message.id ? { ...m, pending: true, failed: false } : m)),
    }))
    send(message.id, message.question, message.language)
  }

  function newChat() {
    chatNumber.current += 1
    setChat(EMPTY_CHAT)
    setDraft('')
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
        </div>
        <div className="controls">
          <div className="languages" role="group" aria-label={t.languageLabel}>
            {Object.entries(LANGUAGES).map(([code, name]) => (
              <button key={code} type="button" lang={code} aria-pressed={language === code} onClick={() => setLanguage(code)}>
                {name}
              </button>
            ))}
          </div>
          <button type="button" className="icon" onClick={chooseTheme} aria-label={theme === 'dark' ? t.lightTheme : t.darkTheme}>
            {theme === 'dark' ? '☀' : '☾'}
          </button>
          <button type="button" className="icon" onClick={newChat} disabled={!messages.length} aria-label={t.newChat} title={t.newChat}>
            ＋
          </button>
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
                      {words.failed}{' '}
                      <button type="button" onClick={() => retry(message)} disabled={busy}>
                        {words.retry}
                      </button>
                    </p>
                  )}
                  {message.reply && <Answer message={message} isLast={isLast} onAsk={ask} />}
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
          onChange={setDraft}
          busy={busy}
          onSend={(question) => {
            setDraft('')
            ask(question)
          }}
        />
        <p className="notice">{t.notice}</p>
      </footer>
    </div>
  )
}

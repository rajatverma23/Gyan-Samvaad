import { useState } from 'react'
import { connect, defaultServer, readAddress, serverAddress } from './api.js'

/** Where the app server is: asked on the first start (with the public server filled in), and when the
 * server is changed. */
export default function ServerScreen({ t, onConnected, onCancel }) {
  const [text, setText] = useState(() => serverAddress() ?? defaultServer())
  const [problem, setProblem] = useState(null)
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    const { address, problem: wrong } = readAddress(text)
    if (wrong) return setProblem(wrong)
    setBusy(true)
    setProblem(null)
    try {
      await connect(address)
      onConnected(address)
    } catch {
      setProblem('notServer')
      setBusy(false)
    }
  }

  return (
    <main className="server-screen">
      <span className="mark big" aria-hidden="true">
        ज्ञ
      </span>
      <h2>{t.serverTitle}</h2>
      <p>{t.serverText}</p>
      <form className="form" onSubmit={submit} noValidate>
        <label>
          {t.serverLabel}
          <input
            type="url"
            inputMode="url"
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
            required
            placeholder="https://"
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
        </label>
        {problem && (
          <p className="failed" role="alert">
            {t[problem]}
          </p>
        )}
        <button type="submit" className="primary" disabled={busy || !text.trim()}>
          {busy ? t.connecting : t.connect}
        </button>
        {onCancel && (
          <button type="button" className="quiet" onClick={onCancel}>
            {t.cancel}
          </button>
        )}
      </form>
    </main>
  )
}

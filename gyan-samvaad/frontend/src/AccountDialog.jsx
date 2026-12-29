import { useState } from 'react'
import { deleteAccount, login, logout, register } from './api.js'
import Modal from './Modal.jsx'

function SignInForm({ t, guestQuestions, onSignedIn, onGuestCountStale }) {
  const [creating, setCreating] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [keep, setKeep] = useState(null) // no answer is chosen for the user
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const ask = guestQuestions > 0

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    const details = { email, password, keep_guest_chats: ask ? keep : undefined }
    try {
      const me = await (creating ? register : login)(details)
      onSignedIn(me, ask && keep)
    } catch (failure) {
      const known = { 401: t.errorWrong, 409: t.errorExists, 429: t.errorTooMany }
      if (failure.status === 422) onGuestCountStale() // perhaps guest questions the page did not know of
      setError(known[failure.status] ?? (failure.status === 422 ? t.errorEmail : t.historyFailed))
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit}>
      <div className="tabs" role="group">
        {[false, true].map((mode) => (
          <button
            key={String(mode)}
            type="button"
            aria-pressed={creating === mode}
            onClick={() => {
              setCreating(mode)
              setError(null)
            }}
          >
            {mode ? t.createAccount : t.signIn}
          </button>
        ))}
      </div>
      <label>
        {t.email}
        <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
      </label>
      <label>
        {t.password}
        <input
          type="password"
          required
          minLength={creating ? 8 : 1}
          maxLength={128}
          autoComplete={creating ? 'new-password' : 'current-password'}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {creating && <small>{t.passwordHint}</small>}
      </label>
      {ask && (
        <fieldset>
          <legend>{t.keepQuestion(guestQuestions)}</legend>
          <label className="choice">
            <input type="radio" name="keep" required checked={keep === true} onChange={() => setKeep(true)} />
            {t.keepYes}
          </label>
          <label className="choice">
            <input type="radio" name="keep" checked={keep === false} onChange={() => setKeep(false)} />
            {t.keepNo}
          </label>
        </fieldset>
      )}
      {error && (
        <p className="failed" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className="primary" disabled={busy}>
        {creating ? t.createAccount : t.signIn}
      </button>
      {!creating && <p className="hint">{t.forgot}</p>}
    </form>
  )
}

function SignedIn({ t, email, admin, onSignedOut }) {
  const [deleting, setDeleting] = useState(false)
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)

  async function run(action) {
    setError(null)
    try {
      await action()
      onSignedOut()
    } catch (failure) {
      setError({ 403: t.errorWrongPassword, 429: t.errorTooMany }[failure.status] ?? t.historyFailed)
    }
  }

  return (
    <div className="form">
      <p>
        {t.signedInAs} <strong>{email}</strong>
      </p>
      {admin && <a href="/admin.html">{t.adminPage}</a>}
      <button type="button" className="primary" onClick={() => run(logout)}>
        {t.signOut}
      </button>
      {deleting ? (
        <form
          className="confirm"
          onSubmit={(event) => {
            event.preventDefault()
            run(() => deleteAccount(password))
          }}
        >
          <p>{t.deleteAccountExplained}</p>
          <label>
            {t.password}
            <input type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          <div>
            <button type="submit" className="danger">
              {t.deleteAccountConfirm}
            </button>
            <button type="button" onClick={() => setDeleting(false)}>
              {t.cancel}
            </button>
          </div>
        </form>
      ) : (
        <button type="button" className="quiet" onClick={() => setDeleting(true)}>
          {t.deleteAccount}
        </button>
      )}
      {error && (
        <p className="failed" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}

export default function AccountDialog({ t, me, onSignedIn, onSignedOut, onGuestCountStale, onClose }) {
  return (
    <Modal title={t.account} closeLabel={t.close} onClose={onClose}>
      {me.signed_in ? (
        <SignedIn t={t} email={me.email} admin={me.admin} onSignedOut={onSignedOut} />
      ) : (
        <SignInForm t={t} guestQuestions={me.guest_questions} onSignedIn={onSignedIn} onGuestCountStale={onGuestCountStale} />
      )}
    </Modal>
  )
}

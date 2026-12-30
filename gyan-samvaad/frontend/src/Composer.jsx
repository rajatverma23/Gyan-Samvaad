import { useEffect, useRef } from 'react'
import useRecorder, { canRecord } from './useRecorder.js'

export const MAX_LENGTH = 1000

export default function Composer({ t, value, onChange, onSend, busy, voice, language, onWords }) {
  const box = useRef(null)
  const { state, problem, toggle } = useRecorder(language, onWords)
  const listening = state !== null

  // Grow with the text, up to the height the stylesheet allows
  useEffect(() => {
    const el = box.current
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight}px`
  }, [value])

  function submit(event) {
    event.preventDefault()
    if (value.trim() && !busy && !listening) onSend(value.trim())
  }

  function onKeyDown(event) {
    // While a Hindi input method is composing, Enter picks a word; it must not send
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) submit(event)
  }

  return (
    <>
    {voice && (state === 'recording' || state === 'writing') && (
      <p className="voice-status" role="status">
        {state === 'recording' ? t.recording : t.writingDown}
      </p>
    )}
    {voice && problem && !state && (
      <p className="voice-status failed" role="alert">
        {t[problem]}
      </p>
    )}
    <form className="composer" onSubmit={submit}>
      <textarea
        ref={box}
        rows={1}
        maxLength={MAX_LENGTH}
        aria-label={t.inputLabel}
        placeholder={t.placeholder}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={onKeyDown}
      />
      {voice && canRecord() && (
        <button
          type="button"
          className="mic"
          onClick={toggle}
          disabled={state === 'starting' || state === 'writing'}
          aria-pressed={state === 'recording'}
          aria-label={state === 'recording' ? t.stopRecording : t.record}
          title={state === 'recording' ? t.stopRecording : t.record}
        >
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            {state === 'recording' ? <path d="M7 7h10v10H7z" /> : <path d="M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3ZM5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" />}
          </svg>
        </button>
      )}
      <button type="submit" className="send" disabled={busy || listening || !value.trim()} aria-label={t.send}>
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
          <path d="M12 19V5M5 12l7-7 7 7" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
    </form>
    </>
  )
}

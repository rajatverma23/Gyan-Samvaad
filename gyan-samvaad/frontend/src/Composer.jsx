import { useEffect, useRef } from 'react'

export const MAX_LENGTH = 1000

export default function Composer({ t, value, onChange, onSend, busy }) {
  const box = useRef(null)

  // Grow with the text, up to the height the stylesheet allows
  useEffect(() => {
    const el = box.current
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight}px`
  }, [value])

  function submit(event) {
    event.preventDefault()
    if (value.trim() && !busy) onSend(value.trim())
  }

  function onKeyDown(event) {
    // While a Hindi input method is composing, Enter picks a word; it must not send
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) submit(event)
  }

  return (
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
      <button type="submit" className="send" disabled={busy || !value.trim()} aria-label={t.send}>
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
          <path d="M12 19V5M5 12l7-7 7 7" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
    </form>
  )
}

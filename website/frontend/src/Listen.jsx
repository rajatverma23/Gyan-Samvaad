import { useEffect, useRef, useState } from 'react'
import { speak } from './api.js'

let stopOther = null // only one answer is read at a time

/** Read one answer aloud. The sound stays in this page, so a second press does not wait again. */
export default function Listen({ t, messageId }) {
  const [state, setState] = useState(null) // 'preparing', 'playing' or neither
  const [problem, setProblem] = useState(null)
  const audio = useRef(null)
  const turn = useRef(0) // a press while preparing cancels the playing

  function stop() {
    turn.current += 1
    audio.current?.pause()
    setState(null)
  }

  useEffect(
    () => () => {
      turn.current += 1
      if (audio.current) {
        audio.current.pause()
        URL.revokeObjectURL(audio.current.src)
      }
    },
    [],
  )

  async function press() {
    if (state) return stop()
    stopOther?.()
    stopOther = stop
    const mine = ++turn.current
    setProblem(null)
    try {
      if (!audio.current) {
        setState('preparing')
        const sound = new Audio(URL.createObjectURL(await speak(messageId)))
        sound.onended = () => setState(null)
        audio.current = sound
        if (mine !== turn.current) return
      }
      audio.current.currentTime = 0
      setState('playing')
      await audio.current.play()
    } catch (error) {
      if (mine !== turn.current) return
      setState(null)
      // Some browsers only play straight after a press, and preparing took too long for that
      if (error.name === 'NotAllowedError') setProblem('pressAgain')
      else setProblem(error.status === 429 ? 'voiceTooMany' : 'voiceFailed')
    }
  }

  return (
    <>
      <button type="button" className="listen" onClick={press} aria-pressed={state !== null}>
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          {state ? <path d="M7 7h10v10H7z" /> : <path d="M4 9v6h4l5 4V5L8 9H4Zm12.5-.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12" />}
        </svg>
        {state === 'preparing' ? t.preparingAudio : state === 'playing' ? t.stopListening : t.listen}
      </button>
      {problem && (
        <span className={problem === 'pressAgain' ? 'saved' : 'failed'} role="alert">
          {t[problem]}
        </span>
      )}
    </>
  )
}

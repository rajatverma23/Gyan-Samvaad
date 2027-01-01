import { useEffect, useRef, useState } from 'react'
import { transcribe } from './api.js'

export const MAX_SECONDS = 60
const PROBLEMS = { 422: 'heardNothing', 429: 'voiceTooMany' }

/** Browsers give the microphone only to pages served over HTTPS, or from this computer. */
export const canRecord = () => Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder)

/**
 * Record a spoken question and have it written down. `state` is 'starting', 'recording', 'writing'
 * or null, `problem` the name of a message to show. The words are handed to `onWords`.
 */
export default function useRecorder(language, onWords) {
  const [state, setState] = useState(null)
  const [problem, setProblem] = useState(null)
  const recorder = useRef(null)
  const gone = useRef(false)

  function stop() {
    if (recorder.current?.state === 'recording') recorder.current.stop()
  }

  useEffect(() => {
    gone.current = false
    return () => {
      gone.current = true
      stop()
    }
  }, [])

  async function start() {
    setProblem(null)
    setState('starting')
    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch {
      setProblem('micDenied')
      setState(null)
      return
    }
    const parts = []
    const next = new MediaRecorder(stream)
    const limit = setTimeout(stop, MAX_SECONDS * 1000)
    next.ondataavailable = (event) => parts.push(event.data)
    next.onstop = async () => {
      clearTimeout(limit)
      stream.getTracks().forEach((track) => track.stop()) // the browser's recording light goes out
      if (gone.current) return
      setState('writing')
      try {
        const { text } = await transcribe(new Blob(parts, { type: next.mimeType }), language)
        if (text) onWords(text)
        else setProblem('heardNothing')
      } catch (error) {
        setProblem(PROBLEMS[error.status] ?? 'voiceFailed')
      }
      setState(null)
    }
    recorder.current = next
    next.start()
    setState('recording')
  }

  return { state, problem, toggle: () => (state === 'recording' ? stop() : start()) }
}

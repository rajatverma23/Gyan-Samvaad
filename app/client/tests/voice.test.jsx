import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from '../src/App.jsx'
import { local, SERVER, useServer } from './setup.js'

const reply = {
  conversation_id: 'c-1',
  message_id: 7,
  answer: 'An answer.',
  answered: true,
  answer_source: 'model',
  reference: null,
  sanskrit: null,
  sanskrit_romanised: null,
  suggestion: null,
}

let api
let players // every Audio made
let recorders
let tracks

class FakeRecorder {
  constructor() {
    this.state = 'inactive'
    this.mimeType = 'audio/webm'
    recorders.push(this)
  }
  start() {
    this.state = 'recording'
  }
  stop() {
    this.state = 'inactive'
    this.ondataavailable({ data: new Blob(['sound']) })
    this.onstop()
  }
}

class FakeAudio {
  constructor(src) {
    this.src = src
    this.play = vi.fn(async () => api.playError && Promise.reject(Object.assign(new Error(), { name: api.playError })))
    this.pause = vi.fn()
    players.push(this)
  }
}

function setUpMicrophone(allowed = true) {
  tracks = [{ stop: vi.fn() }]
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true,
    value: { getUserMedia: vi.fn(async () => (allowed ? { getTracks: () => tracks } : Promise.reject(new Error()))) },
  })
}

beforeEach(() => {
  localStorage.clear()
  useServer()
  sessionStorage.clear()
  players = []
  recorders = []
  api = { voice: true, words: 'how to do shavasana', fail: {}, chats: [], transcripts: [], speech: 0, playError: null }
  setUpMicrophone()
  vi.stubGlobal('MediaRecorder', FakeRecorder)
  vi.stubGlobal('Audio', FakeAudio)
  URL.createObjectURL = vi.fn(() => 'blob:answer')
  URL.revokeObjectURL = vi.fn()
  vi.stubGlobal('fetch', local(async (url, { body }) => {
    const ok = (data) => ({ ok: true, status: 200, json: async () => data, blob: async () => new Blob(['wav']) })
    if (url === '/api/me') return ok({ signed_in: false, email: null, guest_questions: 0, speech: api.voice })
    if (url === '/api/chat') {
      api.chats.push(JSON.parse(body))
      return ok(reply)
    }
    const failed = Object.entries(api.fail).find(([part]) => url.includes(part))
    if (failed) return { ok: false, status: failed[1] }
    if (url.startsWith('/api/speech/transcribe')) {
      api.transcripts.push(url)
      return ok({ text: api.words })
    }
    expect(url).toBe('/api/messages/7/speech')
    api.speech += 1
    return ok()
  }))
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  delete navigator.mediaDevices
})

const box = () => screen.getByRole('textbox', { name: /Your question|आपका प्रश्न/ })

async function record(user) {
  await user.click(await screen.findByRole('button', { name: 'Ask by voice' }))
  await user.click(await screen.findByRole('button', { name: 'Stop recording' }))
}

test('a spoken question is written into the box, to check before sending', async () => {
  const user = userEvent.setup()
  render(<App />)

  await record(user)

  await waitFor(() => expect(box().value).toBe('how to do shavasana'))
  expect(api.transcripts).toEqual(['/api/speech/transcribe?language=en'])
  expect(api.chats).toEqual([]) // not sent by itself
  expect(tracks[0].stop).toHaveBeenCalled()

  await user.type(box(), '?{Enter}')
  await screen.findByText('An answer.')
  expect(api.chats[0]).toMatchObject({ question: 'how to do shavasana?', input_mode: 'voice' })
})

test('the words are added to what was typed, and clearing the box makes it typed again', async () => {
  const user = userEvent.setup()
  render(<App />)
  await user.type(box(), 'please tell me')

  await record(user)
  await waitFor(() => expect(box().value).toBe('please tell me how to do shavasana'))

  await user.clear(box())
  await user.type(box(), 'yoga{Enter}')
  expect(api.chats[0].input_mode).toBe('typed')
})

test('the question is heard in the language of the page', async () => {
  const user = userEvent.setup()
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'हिन्दी' }))

  await user.click(await screen.findByRole('button', { name: 'बोलकर पूछें' }))
  expect(screen.getByRole('status').textContent).toContain('सुन रहे हैं')
  await user.click(screen.getByRole('button', { name: 'रिकॉर्डिंग रोकें' }))

  await waitFor(() => expect(api.transcripts).toEqual(['/api/speech/transcribe?language=hi']))
})

test('recording stops by itself after a minute', async () => {
  const user = userEvent.setup()
  render(<App />)
  const microphone = await screen.findByRole('button', { name: 'Ask by voice' })
  vi.useFakeTimers({ shouldAdvanceTime: true })

  await user.click(microphone)
  await act(() => vi.advanceTimersByTimeAsync(60_000))
  vi.useRealTimers()

  expect(recorders[0].state).toBe('inactive')
  await waitFor(() => expect(box().value).toBe('how to do shavasana'))
})

test.each([
  ['nothing heard', () => (api.words = ''), 'Nothing was heard. Please try again.'],
  ['service down', () => (api.fail.transcribe = 503), 'Voice is not available right now.'],
  ['too many', () => (api.fail.transcribe = 429), 'Too many voice requests. Wait a minute.'],
  ['microphone refused', () => setUpMicrophone(false), /microphone is not allowed/],
])('a problem is said: %s', async (_, arrange, message) => {
  arrange()
  const user = userEvent.setup()
  render(<App />)

  await user.click(await screen.findByRole('button', { name: 'Ask by voice' }))
  const stop = screen.queryByRole('button', { name: 'Stop recording' })
  if (stop) await user.click(stop)

  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toMatch(message)
  expect(box().value).toBe('')
})

test('without voice there are no buttons', async () => {
  api.voice = false
  const user = userEvent.setup()
  render(<App />)
  await user.type(box(), 'yoga{Enter}')

  await screen.findByText('An answer.')
  expect(screen.queryByRole('button', { name: 'Ask by voice' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Listen' })).toBeNull()
})

test('a browser that cannot record has no microphone, but can listen', async () => {
  delete navigator.mediaDevices // as on a page without HTTPS
  const user = userEvent.setup()
  render(<App />)
  await user.type(box(), 'yoga{Enter}')

  expect(await screen.findByRole('button', { name: 'Listen' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Ask by voice' })).toBeNull()
})

async function answered(user) {
  render(<App />)
  await user.type(box(), 'yoga{Enter}')
  return screen.findByRole('button', { name: 'Listen' })
}

test('an answer is read, stopped, and read again without asking twice', async () => {
  const user = userEvent.setup()

  await user.click(await answered(user))
  await waitFor(() => expect(players[0].play).toHaveBeenCalledTimes(1))
  await user.click(screen.getByRole('button', { name: 'Stop' }))
  expect(players[0].pause).toHaveBeenCalled()
  await user.click(screen.getByRole('button', { name: 'Listen' }))

  expect(players[0].play).toHaveBeenCalledTimes(2)
  expect(api.speech).toBe(1)
  act(() => players[0].onended())
  expect(screen.getByRole('button', { name: 'Listen' })).toBeTruthy()
})

test('the sound goes with the answer', async () => {
  const user = userEvent.setup()
  await user.click(await answered(user))
  await waitFor(() => expect(players[0].play).toHaveBeenCalled())

  await user.click(screen.getByRole('button', { name: 'New chat' }))

  expect(players[0].pause).toHaveBeenCalled()
  expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:answer')
})

test('a browser that will not play on its own says to press again', async () => {
  api.playError = 'NotAllowedError'
  const user = userEvent.setup()

  await user.click(await answered(user))

  expect((await screen.findByRole('alert')).textContent).toBe('Ready. Press Listen again.')
  api.playError = null
  await user.click(screen.getByRole('button', { name: 'Listen' }))
  expect(players[0].play).toHaveBeenCalledTimes(2)
  expect(api.speech).toBe(1)
})

test('an answer that cannot be read says so', async () => {
  api.fail.speech = 503
  const user = userEvent.setup()

  await user.click(await answered(user))

  expect((await screen.findByRole('alert')).textContent).toBe('Voice is not available right now.')
  expect(screen.getByRole('button', { name: 'Listen' })).toBeTruthy()
})

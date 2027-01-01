import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { readAddress } from '../src/api.js'
import App from '../src/App.jsx'
import { local, SERVER, useServer } from './setup.js'

const openUrl = vi.fn(async () => {})
vi.mock('@tauri-apps/plugin-opener', () => ({ openUrl }))

const EMAIL = 'asha@example.org'
const REPLY = {
  conversation_id: 'c-1',
  message_id: 7,
  answer: 'An answer.',
  answered: true,
  answer_source: 'model',
  reference: { book: 'Haṭha Yoga Pradīpikā', verse_label: 'shloka', verse: '34', page: '7', link: 'https://example.org/manuscript' },
  sanskrit: null,
  sanskrit_romanised: null,
  suggestion: null,
}

/** The app server, as seen from one device: it hands out tokens and checks them. */
let api
function fakeServer() {
  const state = { healthy: true, speech: false, accountTokens: new Set(), guestQuestions: 0, calls: [] }
  state.fetch = local(async (url, { method = 'GET', headers = {}, body }) => {
    state.calls.push({ call: `${method} ${url}`, headers, body: typeof body === 'string' ? JSON.parse(body) : body })
    const ok = (data) => ({ ok: true, status: data === undefined ? 204 : 200, json: async () => data, blob: async () => new Blob(['wav']) })
    const signedIn = state.accountTokens.has(headers.Authorization?.replace('Bearer ', ''))
    if (url.startsWith('OTHER ')) {
      return url === 'OTHER https://other.test/api/health' ? ok({ status: 'ok' }) : { ok: false, status: 502 }
    }
    if (url === '/api/health') return state.healthy ? ok({ status: 'ok' }) : { ok: false, status: 503 }
    if (url === '/api/me') {
      const guest = !signedIn && headers['X-Guest-Token'] ? state.guestQuestions : 0
      return ok({ signed_in: signedIn, email: signedIn ? EMAIL : null, guest_questions: guest, speech: state.speech })
    }
    if (url === '/api/chat') {
      if (!signedIn) state.guestQuestions += 1
      return ok({ ...REPLY, guest_token: signedIn || headers['X-Guest-Token'] ? null : 'guest-1' })
    }
    if (url === '/api/auth/login') {
      const token = `account-${state.accountTokens.size + 1}`
      state.accountTokens.add(token)
      const moved = JSON.parse(body).keep_guest_chats === true
      return ok({ token, forget_guest_token: moved, me: { signed_in: true, email: EMAIL, guest_questions: 0, speech: state.speech } })
    }
    if (url === '/api/auth/logout' || url === '/api/account') return ok()
    if (url.endsWith('/speech')) return ok('audio')
    return { ok: false, status: 404, json: async () => ({}) }
  })
  state.last = (call) => state.calls.filter((c) => c.call === call).at(-1)
  return state
}

const stored = (key) => JSON.parse(localStorage.getItem(key))

beforeEach(() => {
  localStorage.clear()
  useServer()
  api = fakeServer()
  vi.stubGlobal('fetch', api.fetch)
  openUrl.mockClear()
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  delete window.__TAURI_INTERNALS__
})

async function connectTo(user, address) {
  const box = screen.getByLabelText('Server address')
  await user.clear(box)
  await user.type(box, address)
  await user.click(screen.getByRole('button', { name: 'Connect' }))
}

async function ask(user, question = 'How to do Shavasana?') {
  await user.type(screen.getByRole('textbox', { name: 'Your question' }), `${question}{Enter}`)
  await screen.findAllByText('An answer.')
}

async function signIn(user, keep) {
  await user.click(await screen.findByRole('button', { name: 'Sign in' }))
  const dialog = screen.getByRole('dialog')
  await user.type(within(dialog).getByLabelText('Email'), EMAIL)
  await user.type(within(dialog).getByLabelText(/^Password/), 'correct horse')
  if (keep !== undefined) await user.click(within(dialog).getByRole('radio', { name: keep ? 'Yes, add to the account' : 'No, leave with the guest' }))
  await user.click(dialog.querySelector('button[type="submit"]'))
  await screen.findByRole('button', { name: `Account: ${EMAIL}` })
}

test.each([
  ['gyan.example.org', 'https://gyan.example.org'],
  ['  https://gyan.example.org/ ', 'https://gyan.example.org'],
  ['https://example.org/gyan/', 'https://example.org/gyan'],
  ['http://127.0.0.1:8110', 'http://127.0.0.1:8110'],
  ['http://localhost:8110', 'http://localhost:8110'],
])('the address %s is read as %s', (typed, address) => {
  expect(readAddress(typed)).toEqual({ address })
})

test.each([
  ['http://gyan.example.org', 'notSecure'],
  ['http://192.168.1.5:8110', 'notSecure'],
  ['ftp://gyan.example.org', 'notAddress'],
  ['https://', 'notAddress'],
  ['https://user:pass@gyan.example.org', 'notAddress'],
  ['https://gyan.example.org/?next=elsewhere', 'notAddress'],
  ['not an address', 'notAddress'],
])('the address %s is refused: %s', (typed, problem) => {
  expect(readAddress(typed)).toEqual({ problem })
})

test('the first start asks for the server, and checks it before keeping it', async () => {
  localStorage.clear()
  const user = userEvent.setup()
  render(<App />)

  expect(screen.getByRole('heading', { name: 'Connect to a server' })).toBeTruthy()
  await connectTo(user, 'http://gyan.test')
  expect((await screen.findByRole('alert')).textContent).toBe('The address must start with https://.')
  api.healthy = false
  await connectTo(user, 'gyan.test')
  expect((await screen.findByRole('alert')).textContent).toContain('No Gyan Samvaad server answered')
  expect(stored('server')).toBeNull()

  api.healthy = true
  await connectTo(user, 'gyan.test')

  expect(await screen.findByRole('heading', { name: 'Ask about yoga' })).toBeTruthy()
  expect(stored('server')).toBe(SERVER)
  expect(screen.queryByRole('button', { name: 'Cancel' })).toBeNull() // nothing to go back to
})

test("the guest token is kept from the first answer and sent from then on", async () => {
  const user = userEvent.setup()
  render(<App />)

  await ask(user, 'first')
  expect(api.last('POST /api/chat').headers['X-Guest-Token']).toBeUndefined()
  expect(stored('guestToken')).toBe('guest-1')

  await ask(user, 'second')
  expect(api.last('POST /api/chat').headers['X-Guest-Token']).toBe('guest-1')
})

test.each([
  [true, null],
  [false, 'guest-1'],
])('signing in with keep_guest_chats %s keeps the guest token: %s', async (keep, guest) => {
  const user = userEvent.setup()
  render(<App />)
  await ask(user) // the server now counts a guest question, so the app asks what to do with it
  await signIn(user, keep)

  expect(stored('accountToken')).toBe('account-1')
  expect(stored('guestToken')).toBe(guest)
  await ask(user, 'as the account')
  expect(api.last('POST /api/chat').headers.Authorization).toBe('Bearer account-1')
})

test('signing out forgets the account token on this device', async () => {
  const user = userEvent.setup()
  render(<App />)
  await signIn(user)

  await user.click(screen.getByRole('button', { name: `Account: ${EMAIL}` }))
  await user.click(screen.getByRole('button', { name: 'Sign out' }))

  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeTruthy()
  expect(api.last('POST /api/auth/logout').headers.Authorization).toBe('Bearer account-1')
  expect(stored('accountToken')).toBeNull()
})

test('signing out works on the device even when the server cannot be reached', async () => {
  const user = userEvent.setup()
  render(<App />)
  await signIn(user)
  const answer = api.fetch.inner.getMockImplementation()
  api.fetch.inner.mockImplementation(async (url, options) =>
    url === '/api/auth/logout' ? Promise.reject(new TypeError('offline')) : answer(url, options))

  await user.click(screen.getByRole('button', { name: `Account: ${EMAIL}` }))
  await user.click(screen.getByRole('button', { name: 'Sign out' }))

  await waitFor(() => expect(stored('accountToken')).toBeNull())
})

test('deleting the account forgets its token', async () => {
  const user = userEvent.setup()
  render(<App />)
  await signIn(user)

  await user.click(screen.getByRole('button', { name: `Account: ${EMAIL}` }))
  await user.click(screen.getByRole('button', { name: 'Delete account' }))
  await user.type(screen.getByLabelText('Password'), 'correct horse')
  await user.click(screen.getByRole('button', { name: 'Delete my account' }))

  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeTruthy()
  expect(stored('accountToken')).toBeNull()
})

test('a sign-in the server no longer knows is forgotten', async () => {
  localStorage.setItem('accountToken', JSON.stringify('expired'))
  render(<App />)

  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeTruthy()
  expect(stored('accountToken')).toBeNull()
})

test('changing the server asks first, then forgets the tokens and the chat', async () => {
  const user = userEvent.setup()
  render(<App />)
  await ask(user, 'private question')
  await signIn(user, true)

  await user.click(screen.getByRole('button', { name: `Account: ${EMAIL}` }))
  expect(screen.getByText(SERVER)).toBeTruthy()
  await user.click(screen.getByRole('button', { name: 'Change server' }))
  expect(screen.getByRole('alertdialog').textContent).toContain('signed out on this device')
  await user.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Change server' }))

  // Going back keeps everything
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  expect(await screen.findByText('private question')).toBeTruthy()
  expect(stored('accountToken')).toBe('account-1')

  await user.click(screen.getByRole('button', { name: `Account: ${EMAIL}` }))
  await user.click(screen.getByRole('button', { name: 'Change server' }))
  await user.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Change server' }))
  await connectTo(user, 'https://other.test')

  expect(await screen.findByRole('heading', { name: 'Ask about yoga' })).toBeTruthy()
  expect(stored('server')).toBe('https://other.test')
  expect(stored('accountToken')).toBeNull()
  expect(stored('guestToken')).toBeNull()
  expect(screen.queryByText('private question')).toBeNull()
})

test('an answer is read aloud with the tokens sent', async () => {
  api.speech = true
  vi.stubGlobal('Audio', class {
    constructor(src) {
      this.src = src
    }
    play = async () => {}
    pause() {}
  })
  URL.createObjectURL = vi.fn(() => 'blob:answer')
  URL.revokeObjectURL = vi.fn()
  const user = userEvent.setup()
  render(<App />)
  await ask(user)

  await user.click(await screen.findByRole('button', { name: 'Listen' }))

  await waitFor(() => expect(api.last('POST /api/messages/7/speech')).toBeTruthy())
  expect(api.last('POST /api/messages/7/speech').headers['X-Guest-Token']).toBe('guest-1')
  expect(URL.createObjectURL).toHaveBeenCalled()
})

test("in the app, a manuscript opens in the device's browser, not in the app's window", async () => {
  window.__TAURI_INTERNALS__ = {}
  const user = userEvent.setup()
  render(<App />)
  await ask(user)

  await user.click(screen.getByRole('link', { name: /View manuscript/ }))

  await waitFor(() => expect(openUrl).toHaveBeenCalledWith('https://example.org/manuscript'))
})

test('nothing is sent anywhere but the chosen server', async () => {
  const user = userEvent.setup()
  render(<App />)
  await ask(user)
  await signIn(user, true)

  expect(api.calls.filter(({ call }) => call.includes('OTHER'))).toEqual([])
})

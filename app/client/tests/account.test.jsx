import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from '../src/App.jsx'
import { local, SERVER, useServer } from './setup.js'

const EMAIL = 'asha@example.org'
const reply = (answer) => ({
  conversation_id: 'c-1',
  message_id: 1,
  answer,
  answered: true,
  answer_source: 'model',
  reference: null,
  sanskrit: null,
  sanskrit_romanised: null,
  suggestion: null,
})

/** Behaves like the API for one browser. */
let api
function fakeApi() {
  const state = { me: { signed_in: false, email: null, guest_questions: 0 }, chats: [], calls: [], fail: {} }
  state.fetch = local(async (url, { method, body }) => {
    const call = `${method} ${url}`
    state.calls.push([call, body && JSON.parse(body)])
    const ok = (data) => ({ ok: true, status: data === undefined ? 204 : 200, json: async () => data })
    if (state.fail[call]) return { ok: false, status: state.fail[call] }
    if (call === 'GET /api/me') return ok({ ...state.me })
    if (call === 'POST /api/chat') return ok({ ...reply('An answer.'), guest_token: state.me.signed_in ? null : 'guest-token' })
    if (call === 'POST /api/auth/login' || call === 'POST /api/auth/register') {
      const moved = JSON.parse(body).keep_guest_chats === true
      state.me = { signed_in: true, email: EMAIL, guest_questions: 0 }
      return ok({ token: 'account-token', forget_guest_token: moved, me: { ...state.me } })
    }
    if (call === 'POST /api/auth/logout' || call === 'DELETE /api/account') {
      state.me = { signed_in: false, email: null, guest_questions: 0 }
      return ok()
    }
    if (call === 'GET /api/conversations') return ok(state.chats.map(({ messages, ...summary }) => summary))
    if (call === 'DELETE /api/conversations') {
      state.chats = []
      return ok()
    }
    const id = url.split('/').pop()
    if (method === 'DELETE') {
      state.chats = state.chats.filter((c) => c.id !== id)
      return ok()
    }
    return ok(state.chats.find((c) => c.id === id))
  })
  state.sent = (call) => state.calls.filter(([name]) => name === call).map(([, body]) => body)
  return state
}

const chat = (id, title) => ({
  id,
  title,
  language: 'en',
  questions: 1,
  updated_at: '2026-12-28T10:00:00Z',
  messages: [{ question: title, language: 'en', reply: { ...reply(`Answer to ${title}`), conversation_id: id } }],
})

beforeEach(() => {
  localStorage.clear()
  useServer()
  sessionStorage.clear()
  api = fakeApi()
  vi.stubGlobal('fetch', api.fetch)
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function askAsGuest(user) {
  api.me.guest_questions = 2
  await user.type(screen.getByRole('textbox', { name: 'Your question' }), 'my question{Enter}')
  await screen.findByText('An answer.')
}

async function openSignIn(user) {
  await user.click(await screen.findByRole('button', { name: 'Sign in' }))
  return screen.getByRole('dialog')
}

async function fillIn(user, dialog) {
  await user.type(within(dialog).getByLabelText('Email'), EMAIL)
  await user.type(within(dialog).getByLabelText(/^Password/), 'correct horse')
}

const submit = (user, dialog) => user.click(dialog.querySelector('button[type="submit"]'))

test('signing in without guest chats asks nothing extra', async () => {
  const user = userEvent.setup()
  render(<App />)

  const dialog = await openSignIn(user)
  expect(within(dialog).queryByRole('radio')).toBeNull()
  await fillIn(user, dialog)
  await submit(user, dialog)

  expect(await screen.findByRole('button', { name: `Account: ${EMAIL}` })).toBeTruthy()
  expect(api.sent('POST /api/auth/login')).toEqual([{ email: EMAIL, password: 'correct horse' }])
  expect(screen.queryByRole('dialog')).toBeNull()
})

test.each([
  ['Yes, add to the account', true],
  ['No, leave with the guest', false],
])('the guest chats question must be answered: %s', async (answer, kept) => {
  const user = userEvent.setup()
  render(<App />)
  await askAsGuest(user)

  const dialog = await openSignIn(user)
  expect(within(dialog).getByText('Add the 2 questions asked here to this account?')).toBeTruthy()
  expect(within(dialog).getAllByRole('radio').map((r) => r.checked)).toEqual([false, false])
  await fillIn(user, dialog)
  await submit(user, dialog)
  expect(api.sent('POST /api/auth/login')).toEqual([]) // not without an answer

  await user.click(within(dialog).getByRole('radio', { name: answer }))
  await submit(user, dialog)

  await screen.findByRole('button', { name: `Account: ${EMAIL}` })
  expect(api.sent('POST /api/auth/login')[0].keep_guest_chats).toBe(kept)
  expect(screen.queryByText('An answer.') !== null).toBe(kept) // left behind: off the screen
})

test('creating an account', async () => {
  api.fail['POST /api/auth/register'] = 409
  const user = userEvent.setup()
  render(<App />)

  const dialog = await openSignIn(user)
  await user.click(within(dialog).getByRole('button', { name: 'Create account' }))
  await fillIn(user, dialog)
  await submit(user, dialog)
  expect((await within(dialog).findByRole('alert')).textContent).toBe('There is already an account with this email.')

  delete api.fail['POST /api/auth/register']
  await submit(user, dialog)
  expect(await screen.findByRole('button', { name: `Account: ${EMAIL}` })).toBeTruthy()
})

test('a wrong password is said so', async () => {
  api.fail['POST /api/auth/login'] = 401
  const user = userEvent.setup()
  render(<App />)

  const dialog = await openSignIn(user)
  await fillIn(user, dialog)
  await submit(user, dialog)

  expect((await within(dialog).findByRole('alert')).textContent).toBe('Wrong email or password.')
})

test('a past chat can be opened and continued', async () => {
  api.chats = [chat('c-9', 'old question')]
  const user = userEvent.setup()
  render(<App />)

  await user.click(screen.getByRole('button', { name: 'History' }))
  expect(await screen.findByText(/remembered on this device/)).toBeTruthy()
  await user.click(await screen.findByRole('button', { name: /^old question/ }))

  expect(await screen.findByText('Answer to old question')).toBeTruthy()
  expect(screen.queryByRole('dialog')).toBeNull()
  await user.type(screen.getByRole('textbox'), 'and then?{Enter}')
  await waitFor(() => expect(api.sent('POST /api/chat')[0].conversation_id).toBe('c-9'))
})

test('deleting one chat asks first, and clears it from the screen if open', async () => {
  api.chats = [chat('c-9', 'first chat'), chat('c-8', 'second chat')]
  const user = userEvent.setup()
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'History' }))
  await user.click(await screen.findByRole('button', { name: /^first chat/ }))
  await user.click(screen.getByRole('button', { name: 'History' }))

  await user.click(await screen.findByRole('button', { name: 'Delete this chat: first chat' }))
  expect(screen.getByRole('alertdialog').textContent).toContain('no link to you')
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  expect(api.sent('DELETE /api/conversations/c-9')).toEqual([])

  await user.click(screen.getByRole('button', { name: 'Delete this chat: first chat' }))
  await user.click(screen.getByRole('button', { name: 'Delete' }))

  await waitFor(() => expect(screen.queryByRole('button', { name: /^first chat/ })).toBeNull())
  expect(screen.getByRole('button', { name: /^second chat/ })).toBeTruthy()
  expect(screen.queryByText('Answer to first chat')).toBeNull()
})

test('deleting all history', async () => {
  api.chats = [chat('c-9', 'first chat'), chat('c-8', 'second chat')]
  const user = userEvent.setup()
  render(<App />)

  await user.click(screen.getByRole('button', { name: 'History' }))
  await user.click(await screen.findByRole('button', { name: 'Delete all history' }))
  await user.click(screen.getByRole('button', { name: 'Delete' }))

  expect(await screen.findByText('No saved chats yet.')).toBeTruthy()
  expect(api.sent('DELETE /api/conversations')).toHaveLength(1)
})

test('signing out clears the screen', async () => {
  api.me = { signed_in: true, email: EMAIL, guest_questions: 0 }
  const user = userEvent.setup()
  render(<App />)
  await screen.findByRole('button', { name: `Account: ${EMAIL}` })
  await user.type(screen.getByRole('textbox'), 'private question{Enter}')
  await screen.findByText('An answer.')

  await user.click(screen.getByRole('button', { name: `Account: ${EMAIL}` }))
  await user.click(screen.getByRole('button', { name: 'Sign out' }))

  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeTruthy()
  expect(screen.queryByText('private question')).toBeNull()
  expect(localStorage.getItem('chat')).not.toContain('private question')
})

test("an account's chat is not shown once the account is signed out", async () => {
  api.me = { signed_in: true, email: EMAIL, guest_questions: 0 }
  const user = userEvent.setup()
  render(<App />)
  await screen.findByRole('button', { name: `Account: ${EMAIL}` })
  await user.type(screen.getByRole('textbox'), 'private question{Enter}')
  await screen.findByText('An answer.')

  cleanup()
  api.me = { signed_in: false, email: null, guest_questions: 0 } // the sign-in ran out
  render(<App />)

  await waitFor(() => expect(screen.queryByText('private question')).toBeNull())
})

test('deleting the account needs the password', async () => {
  api.me = { signed_in: true, email: EMAIL, guest_questions: 0 }
  api.fail['DELETE /api/account'] = 403
  const user = userEvent.setup()
  render(<App />)

  await user.click(await screen.findByRole('button', { name: `Account: ${EMAIL}` }))
  await user.click(screen.getByRole('button', { name: 'Delete account' }))
  expect(screen.getByRole('dialog').textContent).toContain('cannot be undone')
  await user.type(screen.getByLabelText('Password'), 'nope')
  await user.click(screen.getByRole('button', { name: 'Delete my account' }))
  expect((await screen.findByRole('alert')).textContent).toBe('Wrong password.')

  delete api.fail['DELETE /api/account']
  await user.click(screen.getByRole('button', { name: 'Delete my account' }))
  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeTruthy()
  expect(api.sent('DELETE /api/account')).toEqual([{ password: 'nope' }, { password: 'nope' }])
})

test('the account and history screens are in Hindi too', async () => {
  const user = userEvent.setup()
  render(<App />)

  await user.click(screen.getByRole('button', { name: 'हिन्दी' }))
  await user.click(await screen.findByRole('button', { name: 'साइन इन' }))
  expect(screen.getByRole('dialog').textContent).toContain('पासवर्ड भूल गए?')
  await user.click(screen.getByRole('button', { name: 'बंद करें' }))

  await user.click(screen.getByRole('button', { name: 'पुरानी बातचीत' }))
  expect(await screen.findByText('अभी कोई सहेजी हुई बातचीत नहीं है।')).toBeTruthy()
})

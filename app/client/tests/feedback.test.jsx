import { cleanup, render, screen, waitFor } from '@testing-library/react'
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

let sent // the feedback requests, as [method, body]
let failing
let past // the feedback on the chat in history

beforeEach(() => {
  localStorage.clear()
  useServer()
  sessionStorage.clear()
  sent = []
  failing = false
  past = null
  vi.stubGlobal('fetch', local(async (url, { method, body }) => {
    const ok = (data) => ({ ok: true, status: data === undefined ? 204 : 200, json: async () => data })
    if (url === '/api/me') return ok({ signed_in: false, email: null, guest_questions: 0 })
    if (url === '/api/chat') return ok(reply)
    if (url === '/api/conversations') {
      return ok([{ id: 'c-1', title: 'old question', language: 'en', questions: 1, updated_at: '2026-12-29T10:00:00Z' }])
    }
    if (url === '/api/conversations/c-1') {
      return ok({ id: 'c-1', messages: [{ question: 'old question', language: 'en', reply, feedback: past }] })
    }
    expect(url).toBe('/api/messages/7/feedback')
    if (failing) return { ok: false, status: 500 }
    sent.push([method, body && JSON.parse(body)])
    return ok(method === 'PUT' ? JSON.parse(body) : undefined)
  }))
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function ask(user, question = 'my question') {
  render(<App />)
  await user.type(screen.getByRole('textbox', { name: 'Your question' }), `${question}{Enter}`)
  await screen.findByText('An answer.')
}

const up = () => screen.getByRole('button', { name: 'Helpful answer' })
const down = () => screen.getByRole('button', { name: 'Not helpful' })
const pressed = () => [up(), down()].map((b) => b.getAttribute('aria-pressed') === 'true')
const commentBox = () => screen.queryByRole('textbox', { name: 'Comment (optional)' })

test('a vote is saved at once, and a comment can follow', async () => {
  const user = userEvent.setup()
  await ask(user)
  expect(pressed()).toEqual([false, false])
  expect(commentBox()).toBeNull()

  await user.click(down())
  await waitFor(() => expect(pressed()).toEqual([false, true]))
  expect(sent).toEqual([['PUT', { rating: -1, comment: null }]])

  await user.type(commentBox(), '  wrong pose ')
  await user.click(screen.getByRole('button', { name: 'Save comment' }))

  expect((await screen.findByRole('status')).textContent).toBe('Comment saved. Thank you.')
  expect(sent[1]).toEqual(['PUT', { rating: -1, comment: 'wrong pose' }])
  expect(commentBox()).toBeNull()
  await user.click(screen.getByRole('button', { name: 'Edit comment' }))
  expect(commentBox().value).toBe('wrong pose')
})

test('the vote can be changed or taken back', async () => {
  const user = userEvent.setup()
  await ask(user)

  await user.click(up())
  await user.type(await screen.findByRole('textbox', { name: 'Comment (optional)' }), 'good')
  await user.click(down())
  await waitFor(() => expect(pressed()).toEqual([false, true]))
  expect(commentBox().value).toBe('') // the old words were about the other thumb

  await user.click(down())
  await waitFor(() => expect(pressed()).toEqual([false, false]))
  expect(sent.at(-1)).toEqual(['DELETE', undefined])
  expect(commentBox()).toBeNull()
})

test('the comment box can be closed and the vote stays', async () => {
  const user = userEvent.setup()
  await ask(user)

  await user.click(up())
  await user.click(await screen.findByRole('button', { name: 'Cancel' }))

  expect(commentBox()).toBeNull()
  expect(pressed()).toEqual([true, false])
  expect(screen.getByRole('button', { name: 'Add a comment' })).toBeTruthy()
  expect(sent).toHaveLength(1)
})

test('a vote that cannot be saved is not shown as given', async () => {
  failing = true
  const user = userEvent.setup()
  await ask(user)

  await user.click(up())

  expect((await screen.findByRole('alert')).textContent).toBe('Could not save. Please try again.')
  expect(pressed()).toEqual([false, false])
})

test('the vote is still shown after a reload', async () => {
  const user = userEvent.setup()
  await ask(user)
  await user.click(up())
  await waitFor(() => expect(pressed()).toEqual([true, false]))

  cleanup()
  render(<App />)

  expect(pressed()).toEqual([true, false])
})

test('a chat from history shows its votes', async () => {
  past = { rating: -1, comment: 'wrong pose' }
  const user = userEvent.setup()
  render(<App />)

  await user.click(screen.getByRole('button', { name: 'History' }))
  await user.click(await screen.findByRole('button', { name: /^old question/ }))

  await screen.findByText('An answer.')
  expect(pressed()).toEqual([false, true])
  await user.click(screen.getByRole('button', { name: 'Edit comment' }))
  expect(commentBox().value).toBe('wrong pose')
})

test('an answer asked in Hindi is rated in Hindi', async () => {
  const user = userEvent.setup()
  render(<App />)
  await user.click(screen.getByRole('button', { name: 'हिन्दी' }))
  await user.type(screen.getByRole('textbox', { name: 'आपका प्रश्न' }), 'मेरा प्रश्न{Enter}')

  await user.click(await screen.findByRole('button', { name: 'उत्तर उपयोगी नहीं था' }))

  expect(await screen.findByRole('textbox', { name: 'टिप्पणी (वैकल्पिक)' })).toBeTruthy()
})

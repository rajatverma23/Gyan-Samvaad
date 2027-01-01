import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from '../src/App.jsx'
import { local, SERVER, useServer } from './setup.js'

const REPLY = {
  conversation_id: 'c-1',
  message_id: 1,
  answer: 'Lie flat on your back.',
  answered: true,
  answer_source: 'model',
  reference: {
    book: 'Haṭha Yoga Pradīpikā',
    verse_label: 'shloka',
    verse: '34',
    page: '7',
    link: 'https://example.org/manuscript',
  },
  sanskrit: 'उत्तानं शव-वद् भूमौ',
  sanskrit_romanised: 'uttānaṁ śhava-vad bhūmau',
  suggestion: 'What happens by performing Shavasana?',
}

let replies // each: fields of a reply, an HTTP status, or a promise
let me
const chatCalls = () => fetch.mock.calls.filter(([url]) => url === '/api/chat')
const sent = () => chatCalls().map(([, options]) => JSON.parse(options.body))

beforeEach(() => {
  localStorage.clear()
  useServer()
  sessionStorage.clear()
  document.documentElement.dataset.theme = 'light'
  replies = []
  me = { signed_in: false, email: null, guest_questions: 0 }
  vi.stubGlobal(
    'fetch',
    local(async (url) => {
      if (url === '/api/me') return { ok: true, status: 200, json: async () => me }
      const next = await (replies.shift() ?? {})
      if (typeof next === 'number') return { ok: false, status: next }
      return { ok: true, status: 200, json: async () => ({ ...REPLY, ...next }) }
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function ask(user, question) {
  await user.type(screen.getByRole('textbox'), `${question}{Enter}`)
}

test('shows the answer with its verse and reference', async () => {
  const user = userEvent.setup()
  render(<App />)

  await ask(user, 'How to do Shavasana?')

  expect(await screen.findByText(REPLY.answer)).toBeTruthy()
  expect(screen.getByText(REPLY.sanskrit)).toBeTruthy()
  expect(screen.getByText('Śloka 34')).toBeTruthy()
  expect(screen.getByText('Page 7')).toBeTruthy()
  expect(screen.getByRole('link', { name: 'View manuscript' }).getAttribute('href')).toBe(REPLY.reference.link)
  expect(sent()).toEqual([{ question: 'How to do Shavasana?', language: 'en', input_mode: 'typed' }])
  expect(screen.getByRole('textbox').value).toBe('')
})

test('follow-ups and suggestions stay in the same conversation', async () => {
  const user = userEvent.setup()
  render(<App />)
  await ask(user, 'first')

  await user.click(await screen.findByRole('button', { name: REPLY.suggestion }))

  await screen.findByText('Lie flat on your back.', { selector: '.exchange:nth-child(2) p' })
  expect(sent()[1]).toEqual({ question: REPLY.suggestion, language: 'en', input_mode: 'typed', conversation_id: 'c-1' })
})

test('Hindi changes the page and the language asked for', async () => {
  const user = userEvent.setup()
  render(<App />)

  await user.click(screen.getByRole('button', { name: 'हिन्दी' }))
  await user.click(screen.getByRole('button', { name: 'योग क्या है?' }))

  expect(sent()).toEqual([{ question: 'योग क्या है?', language: 'hi', input_mode: 'typed' }])
  expect(await screen.findByText('श्लोक 34')).toBeTruthy()
  expect(document.documentElement.lang).toBe('hi')
  expect(localStorage.getItem('language')).toBe('"hi"')
})

test('an unanswered question and a stored answer are marked', async () => {
  replies = [
    { answered: false, answer_source: 'none', reference: null, sanskrit: null, sanskrit_romanised: null, answer: 'Nothing.' },
    { answer_source: 'stored' },
  ]
  const user = userEvent.setup()
  render(<App />)

  await ask(user, 'unrelated')
  const nothing = (await screen.findByText('Nothing.')).closest('article')
  expect(nothing.className).toContain('unanswered')
  expect(nothing.querySelector('figure')).toBeNull()

  await ask(user, 'another')
  expect(await screen.findByText(/Shown as stored/)).toBeTruthy()
})

test('a link that is not a web address is not offered', async () => {
  replies = [{ reference: { ...REPLY.reference, link: 'javascript:alert(1)' } }]
  const user = userEvent.setup()
  render(<App />)

  await ask(user, 'question')

  await screen.findByText(REPLY.answer)
  expect(screen.queryByRole('link')).toBeNull()
})

test('a failed request can be tried again', async () => {
  replies = [500]
  const user = userEvent.setup()
  render(<App />)

  await ask(user, 'question')
  await user.click(await screen.findByRole('button', { name: 'Try again' }))

  expect(await screen.findByText(REPLY.answer)).toBeTruthy()
  expect(sent()).toHaveLength(2)
  expect(screen.queryByRole('alert')).toBeNull()
})

test('a conversation the server forgot is started again', async () => {
  replies = [{}, 404, { conversation_id: 'c-2' }]
  const user = userEvent.setup()
  render(<App />)
  await ask(user, 'first')
  await screen.findByText(REPLY.answer)

  await ask(user, 'second')
  await screen.findByText(REPLY.answer, { selector: '.exchange:nth-child(2) p' })

  expect(sent()[1].conversation_id).toBe('c-1')
  expect(sent()[2].conversation_id).toBeUndefined()
})

test('only one question is sent at a time, and a late answer does not enter a new chat', async () => {
  let answer
  replies = [new Promise((resolve) => (answer = resolve))]
  const user = userEvent.setup()
  render(<App />)

  await ask(user, 'slow one')
  await ask(user, 'too soon')
  expect(sent()).toHaveLength(1)
  expect(screen.getByRole('textbox').value).toBe('too soon') // kept for later

  await user.click(screen.getByRole('button', { name: 'New chat' }))
  answer({})

  expect(await screen.findByRole('heading', { name: 'Ask about yoga' })).toBeTruthy()
  expect(screen.queryByText(REPLY.answer)).toBeNull()
})

test('Enter does not send while an input method is composing', async () => {
  const user = userEvent.setup()
  render(<App />)
  const box = screen.getByRole('textbox')
  await user.type(box, 'योग')

  box.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', isComposing: true, bubbles: true }))

  expect(sent()).toHaveLength(0)
})

test('the chat survives a reload', async () => {
  const user = userEvent.setup()
  render(<App />)
  await ask(user, 'question')
  await screen.findByText(REPLY.answer)

  cleanup()
  render(<App />)

  const thread = screen.getByRole('log')
  expect(within(thread).getByText(REPLY.answer)).toBeTruthy()
})

test('the theme switches and is remembered', async () => {
  const user = userEvent.setup()
  render(<App />)

  await user.click(screen.getByRole('button', { name: 'Switch to dark theme' }))

  expect(document.documentElement.dataset.theme).toBe('dark')
  expect(localStorage.getItem('theme')).toBe('dark')
  expect(screen.getByRole('button', { name: 'Switch to light theme' })).toBeTruthy()
})

test('too many questions is said so', async () => {
  vi.stubGlobal('fetch', local(async (url) =>
    url === '/api/me'
      ? { ok: true, status: 200, json: async () => ({ signed_in: false, guest_questions: 0 }) }
      : { ok: false, status: 429, json: async () => ({}) },
  ))
  const user = userEvent.setup()
  render(<App />)

  await user.type(screen.getByRole('textbox'), 'yoga{Enter}')

  expect((await screen.findByRole('alert')).textContent).toContain('Too many questions')
})

import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import AdminApp from '../src/admin/AdminApp.jsx'
import App from '../src/App.jsx'

const ADMIN = { signed_in: true, email: 'admin@example.org', guest_questions: 0, admin: true }
const ENTRY = {
  id: 5, imported_as: 'hatha:34', book: 'hatha', question_en: 'How to do Shavasana?', question_hi: null,
  answer_en: 'Lie down.', answer_hi: null, sanskrit: null, sanskrit_romanised: null,
  link: 'https://example.org/m', page: '7', verse: '34', active: true, link_problem: null, edited_at: null,
}
const UNANSWERED = {
  message_id: 3, question: 'What is the capital of France?', searched_as: null, language: 'en', times: 2,
  last_asked: '2026-12-29T10:00:00Z', score: 0.41, refused: false, nearest: { id: 5, question: ENTRY.question_en }, handled: false,
}
const DOWNVOTED = {
  message_id: 8, question: 'How to do Shavasana?', searched_as: null, language: 'en', answer: 'A poor answer.',
  answer_source: 'model', score: 0.9, comment: 'No steps.', asked_at: '2026-12-29T10:00:00Z',
  voted_at: '2026-12-29T10:01:00Z', entry: { id: 5, question: ENTRY.question_en }, handled: false,
}

let api
beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  api = { me: ADMIN, calls: [], refuse: null, unanswered: [UNANSWERED] }
  vi.stubGlobal('fetch', vi.fn(async (url, { method, body }) => {
    const call = `${method} ${url}`
    api.calls.push([call, body && JSON.parse(body)])
    const ok = (data) => ({ ok: true, status: data === undefined ? 204 : 200, json: async () => data })
    if (url === '/api/me') return ok(api.me)
    if (url.startsWith('/api/admin/unanswered')) return ok(api.unanswered)
    if (url.startsWith('/api/admin/downvoted')) return ok([DOWNVOTED])
    if (url === '/api/admin/books') return ok([{ code: 'hatha', name: 'Haṭha Yoga Pradīpikā' }, { code: 'general', name: 'General yoga' }])
    if (url === '/api/admin/handled') {
      api.unanswered = []
      return ok()
    }
    if (url.startsWith('/api/admin/entries?')) {
      return ok({ total: 1, items: [{ ...ENTRY, active: false, link_problem: 'broken link' }] })
    }
    if (method === 'GET') return ok(ENTRY)
    if (api.refuse) return { ok: false, status: 422, json: async () => ({ detail: api.refuse }) }
    return ok(ENTRY)
  }))
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

const sent = (call) => api.calls.filter(([name]) => name === call).map(([, body]) => body)
const field = (name) => screen.getByLabelText(name)

test.each([
  [{ signed_in: false, email: null, admin: false }, /Sign in on the chat page/],
  [{ signed_in: true, email: 'asha@example.org', admin: false }, /asha@example.org is not an admin/],
])('only an admin sees the sections', async (me, message) => {
  api.me = me
  render(<AdminApp />)

  await waitFor(() => expect(screen.getByRole('main').textContent).toMatch(message))
  expect(screen.queryByRole('button', { name: 'Entries' })).toBeNull()
  expect(api.calls).toHaveLength(1)
})

test('the account window links admins to the page', async () => {
  const user = userEvent.setup()
  render(<App />)

  await user.click(await screen.findByRole('button', { name: `Account: ${ADMIN.email}` }))

  expect(screen.getByRole('link', { name: 'Admin page' }).getAttribute('href')).toBe('/admin.html')
})

test('an unanswered question can be turned into an entry', async () => {
  const user = userEvent.setup()
  render(<AdminApp />)

  const card = await screen.findByRole('region', { name: UNANSWERED.question })
  expect(card.textContent).toContain('Asked 2 times')
  expect(card.textContent).toContain('best match 0.41')
  await user.click(within(card).getByRole('button', { name: 'Add an entry' }))

  expect(field('Question (English)').value).toBe(UNANSWERED.question)
  await user.type(field('Answer (English)'), 'Paris.')
  await user.click(screen.getByRole('button', { name: 'Save' }))

  expect((await screen.findByRole('status')).textContent).toContain('Entry saved')
  expect(sent('POST /api/admin/entries')[0]).toMatchObject({
    book: 'general', question_en: UNANSWERED.question, answer_en: 'Paris.', active: true,
  })
  expect(screen.queryByRole('dialog')).toBeNull()
})

test('a Hindi question starts the Hindi field', async () => {
  api.unanswered = [{ ...UNANSWERED, question: 'योग कहाँ है?', language: 'en' }]
  const user = userEvent.setup()
  render(<AdminApp />)

  await user.click(await screen.findByRole('button', { name: 'Add an entry' }))

  expect(field('Question (Hindi)').value).toBe('योग कहाँ है?')
  expect(field('Question (English)').value).toBe('')
})

test('marking a question as handled', async () => {
  const user = userEvent.setup()
  render(<AdminApp />)

  await user.click(await screen.findByRole('button', { name: 'Mark as handled' }))

  expect(await screen.findByText('Nothing to look at.')).toBeTruthy()
  expect(sent('POST /api/admin/handled')).toEqual([{ message_id: 3, handled: true }])
  await user.click(screen.getByRole('checkbox', { name: 'Show handled' }))
  await waitFor(() => expect(sent('GET /api/admin/unanswered?handled=true')).toHaveLength(1))
})

test('a down-voted answer leads to its entry', async () => {
  const user = userEvent.setup()
  render(<AdminApp />)
  await user.click(await screen.findByRole('button', { name: 'Down-voted' }))

  const card = await screen.findByRole('region', { name: DOWNVOTED.question })
  expect(card.textContent).toContain('A poor answer.')
  expect(card.textContent).toContain('No steps.')
  await user.click(within(card).getByRole('button', { name: 'Edit the entry' }))

  const answer = await screen.findByLabelText('Answer (English)')
  expect(answer.value).toBe('Lie down.')
  await user.clear(answer)
  await user.type(answer, 'Lie on your back.')
  await user.click(screen.getByRole('button', { name: 'Save' }))

  await screen.findByRole('status')
  expect(sent('PUT /api/admin/entries/5')[0]).toMatchObject({ answer_en: 'Lie on your back.', verse: '34', question_hi: '' })
})

test('a refused entry says why and keeps what was typed', async () => {
  api.refuse = 'The link cannot be used: broken link.'
  const user = userEvent.setup()
  render(<AdminApp />)
  await user.click(await screen.findByRole('button', { name: 'Entries' }))
  await user.click(await screen.findByRole('button', { name: /How to do Shavasana/ }))
  await user.type(await screen.findByLabelText('Manuscript link'), ' x')

  await user.click(screen.getByRole('button', { name: 'Save' }))

  expect((await screen.findByRole('alert')).textContent).toBe(api.refuse)
  expect(field('Manuscript link').value).toBe('https://example.org/m x')
})

test('closing with unsaved changes asks first', async () => {
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
  const user = userEvent.setup()
  render(<AdminApp />)
  await user.click(await screen.findByRole('button', { name: 'Add an entry' }))

  await user.type(field('Answer (English)'), 'half written')
  await user.click(screen.getByRole('button', { name: 'Close' }))

  expect(confirm).toHaveBeenCalled()
  expect(field('Answer (English)').value).toBe('half written')
  confirm.mockReturnValue(true)
  await user.click(screen.getByRole('button', { name: 'Close' }))
  expect(screen.queryByRole('dialog')).toBeNull()
})

test('entries are searched and filtered', async () => {
  const user = userEvent.setup()
  render(<AdminApp />)
  await user.click(await screen.findByRole('button', { name: 'Entries' }))

  await user.type(screen.getByRole('searchbox'), 'shava{Enter}')
  await user.selectOptions(screen.getByRole('combobox', { name: 'Show' }), 'inactive')

  await waitFor(() => expect(sent('GET /api/admin/entries?search=shava&book=&show=inactive&offset=0')).toHaveLength(1))
  const row = screen.getByRole('button', { name: /How to do Shavasana/ })
  expect(row.textContent).toContain('inactive')
  expect(row.textContent).toContain('broken link')
})

test('the exports are downloads', async () => {
  const user = userEvent.setup()
  render(<AdminApp />)

  await user.click(await screen.findByRole('button', { name: 'Export' }))

  expect(screen.getByRole('link', { name: 'Entries as CSV' }).getAttribute('href')).toBe('/api/admin/export/entries.csv')
  expect(screen.getByRole('link', { name: 'Conversations as JSONL' }).getAttribute('href')).toBe('/api/admin/export/conversations.jsonl')
})

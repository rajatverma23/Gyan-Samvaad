import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from '../src/App.jsx'
import { local } from './setup.js'

const PUBLIC = 'https://gyan-samvaad.example.ts.net'

beforeEach(() => {
  localStorage.clear()
  vi.stubGlobal('fetch', local(async (url) => {
    if (url === '/api/health') return { ok: true, status: 200, json: async () => ({ status: 'ok', service: 'gyan-samvaad-app' }) }
    if (url === '/api/me') return { ok: true, status: 200, json: async () => ({ signed_in: false, email: null, guest_questions: 0 }) }
    if (url === '/api/conversations') return { ok: true, status: 200, json: async () => [] }
    return { ok: false, status: 404, json: async () => ({}) }
  }))
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

const address = () => screen.getByRole('textbox', { name: 'Server address' })

test('the first start offers the public server, so Connect is enough', async () => {
  vi.stubEnv('VITE_DEFAULT_SERVER', PUBLIC)
  render(<App />)
  expect(address().value).toBe(PUBLIC)
})

test('without a public server the address starts empty', () => {
  vi.stubEnv('VITE_DEFAULT_SERVER', '')
  render(<App />)
  expect(address().value).toBe('')
})

test('the test build offers no server', () => {
  vi.stubEnv('VITE_DEFAULT_SERVER', PUBLIC)
  vi.stubEnv('VITE_LAN_TEST', '1')
  render(<App />)
  expect(address().value).toBe('')
})

test('the offered address can be replaced', async () => {
  vi.stubEnv('VITE_DEFAULT_SERVER', PUBLIC)
  const user = userEvent.setup()
  render(<App />)
  await user.clear(address())
  await user.type(address(), 'https://gyan.test')
  expect(address().value).toBe('https://gyan.test')
})

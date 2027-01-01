import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { readAddress } from '../src/api.js'
import App from '../src/App.jsx'
import { local, useServer } from './setup.js'

beforeEach(() => {
  localStorage.clear()
  useServer()
  vi.stubGlobal('fetch', local(async (url) => {
    if (url === '/api/me') return { ok: true, status: 200, json: async () => ({ signed_in: false, email: null, guest_questions: 0 }) }
    if (url === '/api/conversations') return { ok: true, status: 200, json: async () => [] }
    return { ok: true, status: 200, json: async () => ({ status: 'ok' }) }
  }))
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

/** What the Android back button does: the web view goes back one entry. */
async function pressBack() {
  window.history.back()
  await new Promise((resolve) => window.addEventListener('popstate', resolve, { once: true }))
}

test.each([
  ['History', 'History'],
  ['Sign in', 'Account'],
])('the back button closes the %s panel, not the app', async (button, title) => {
  const user = userEvent.setup()
  render(<App />)

  await user.click(await screen.findByRole('button', { name: button }))
  expect(screen.getByRole('heading', { name: title })).toBeTruthy()
  expect(window.history.state?.overlay).toBe(true) // an entry for the back button

  await pressBack()

  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  expect(screen.getByRole('heading', { name: 'Ask about yoga' })).toBeTruthy()
})

test('the back button leaves the change-server screen, keeping the server', async () => {
  const user = userEvent.setup()
  render(<App />)
  await user.click(await screen.findByRole('button', { name: 'Sign in' }))
  await user.click(screen.getByRole('button', { name: 'Change server' }))
  await user.click(screen.getAllByRole('button', { name: 'Change server' }).at(-1))
  expect(screen.getByRole('heading', { name: 'Connect to a server' })).toBeTruthy()

  await pressBack()

  expect(await screen.findByRole('heading', { name: 'Ask about yoga' })).toBeTruthy()
})

test('closing a panel on screen takes its back-button entry away too', async () => {
  const user = userEvent.setup()
  render(<App />)
  await user.click(await screen.findByRole('button', { name: 'History' }))
  expect(window.history.state?.overlay).toBe(true)

  await user.click(screen.getByRole('button', { name: 'Close' }))

  await waitFor(() => expect(window.history.state?.overlay).toBeFalsy())
})

test.each(['http://10.8.1.104:8110', 'http://192.168.1.5:8110', 'http://172.20.0.3'])(
  'only the test build accepts plain http to a private address: %s',
  (address) => {
    expect(readAddress(address)).toEqual({ problem: 'notSecure' })
    vi.stubEnv('VITE_LAN_TEST', '1')
    expect(readAddress(address)).toEqual({ address })
  },
)

test('even the test build refuses plain http to a public address', () => {
  vi.stubEnv('VITE_LAN_TEST', '1')
  for (const address of ['http://gyan.example.org', 'http://8.8.8.8', 'http://172.32.0.1', 'http://10.1.2.3.example.org']) {
    expect(readAddress(address)).toEqual({ problem: 'notSecure' })
  }
})

test('the test build says so on screen; the real one does not', async () => {
  const { unmount } = render(<App />)
  await screen.findByRole('button', { name: 'Sign in' })
  expect(screen.queryByText('test')).toBeNull()
  unmount()

  vi.stubEnv('VITE_LAN_TEST', '1')
  render(<App />)
  expect(await screen.findByText('test')).toBeTruthy()
})

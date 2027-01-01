import { vi } from 'vitest'

/** The server the tests' app is connected to. */
export const SERVER = 'https://gyan.test'

/** Keep the server address, as the app does after the first start. Call after clearing storage. */
export const useServer = () => localStorage.setItem('server', JSON.stringify(SERVER))

/**
 * A stand-in for fetch that sees paths such as /api/chat, as the server does. Its calls are
 * recorded with those paths too, with the headers the app sent.
 */
export function local(fn) {
  const inner = vi.fn(fn)
  const outer = (url, options = {}) => inner(url.startsWith(SERVER) ? url.slice(SERVER.length) : `OTHER ${url}`, options)
  outer.mock = inner.mock
  outer.inner = inner
  return outer
}

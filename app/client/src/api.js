import { forget, load, save } from './storage.js'

const TIMEOUT_MS = 90_000 // a follow-up makes the model work twice
const SPEECH_TIMEOUT_MS = 620_000 // a little over the server's: speaking takes minutes on a busy GPU
const CHECK_TIMEOUT_MS = 10_000

// Kept on this device, in the app's own storage. The tokens belong to one server.
const SERVER = 'server'
const ACCOUNT = 'accountToken'
const GUEST = 'guestToken'

export class ApiError extends Error {
  constructor(status, detail) {
    super(`HTTP ${status}`)
    this.status = status
    this.detail = detail // what the server said was wrong
  }
}

/** The app server's address, such as https://gyan.example.org, or null before the first start. */
export const serverAddress = () => load('localStorage', SERVER, null)

const LOCAL = new Set(['localhost', '127.0.0.1', '[::1]'])
const PRIVATE = /^(10\.\d{1,3}|192\.168|172\.(1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}$/

/** The private-network test build (VITE_LAN_TEST=1): it may also use plain http inside a private network. */
export const lanTest = () => import.meta.env.VITE_LAN_TEST === '1'

/** The public app server, offered on the first start (VITE_DEFAULT_SERVER, set in .env.production).
 * The test build offers none: it is for trying another server. */
export const defaultServer = () => (lanTest() ? '' : (import.meta.env.VITE_DEFAULT_SERVER ?? ''))

/**
 * A typed address made tidy, or the reason it cannot be used: 'notAddress' or 'notSecure'.
 * Plain http is only for a server on this same device, for testing, or in the test build a
 * private network address such as 10.8.1.104 or 192.168.1.5.
 */
export function readAddress(text) {
  let url
  try {
    url = new URL(text.trim().includes('://') ? text.trim() : `https://${text.trim()}`)
  } catch {
    return { problem: 'notAddress' }
  }
  if (!['https:', 'http:'].includes(url.protocol) || !url.hostname || url.username || url.password || url.search || url.hash) {
    return { problem: 'notAddress' }
  }
  const allowed = LOCAL.has(url.hostname) || (lanTest() && PRIVATE.test(url.hostname))
  if (url.protocol === 'http:' && !allowed) return { problem: 'notSecure' }
  return { address: `${url.origin}${url.pathname.replace(/\/+$/, '')}` }
}

/** Check that the address answers as an app server, then keep it. Another server means new tokens. */
export async function connect(address) {
  let health
  try {
    const response = await fetch(`${address}/api/health`, { signal: AbortSignal.timeout(CHECK_TIMEOUT_MS) })
    health = response.ok ? await response.json() : null
  } catch {
    health = null
  }
  if (health?.status !== 'ok') throw new ApiError(0)
  if (address !== serverAddress()) {
    forget('localStorage', ACCOUNT)
    forget('localStorage', GUEST)
  }
  save('localStorage', SERVER, address)
}

/** Who is asking: the account's token once signed in, and this device's guest token. */
function withTokens(headers = {}) {
  const account = load('localStorage', ACCOUNT, null)
  const guest = load('localStorage', GUEST, null)
  return {
    ...headers,
    ...(account && { Authorization: `Bearer ${account}` }),
    ...(guest && { 'X-Guest-Token': guest }),
  }
}

async function detailOf(response) {
  try {
    return (await response.json()).detail
  } catch {
    return undefined
  }
}

async function call(method, path, { body, headers, timeout = TIMEOUT_MS } = {}) {
  const response = await fetch(`${serverAddress()}${path}`, {
    method,
    headers: withTokens(headers),
    body,
    signal: AbortSignal.timeout(timeout),
  })
  if (!response.ok) throw new ApiError(response.status, await detailOf(response))
  return response
}

export async function request(method, path, data) {
  const response = await call(method, path, {
    body: data ? JSON.stringify(data) : undefined,
    headers: data ? { 'Content-Type': 'application/json' } : undefined,
  })
  return response.status === 204 ? null : response.json()
}

export async function askQuestion({ question, language, conversationId, inputMode }) {
  try {
    const reply = await request('POST', '/api/chat', {
      question,
      language,
      input_mode: inputMode,
      conversation_id: conversationId ?? undefined,
    })
    if (reply.guest_token) save('localStorage', GUEST, reply.guest_token) // given on a guest's first question
    return reply
  } catch (error) {
    // The conversation is gone, or belongs to someone who has since signed out: start a new one
    if (error.status === 404 && conversationId) return askQuestion({ question, language, inputMode })
    throw error
  }
}

/** The words of a recording. */
export const transcribe = async (recording, language) =>
  (await call('POST', `/api/speech/transcribe?language=${language}`, {
    headers: { 'Content-Type': recording.type || 'application/octet-stream' },
    body: recording,
    timeout: SPEECH_TIMEOUT_MS,
  })).json()

/** An answer read aloud. Fetched, not linked, because the request must carry the tokens. */
export const speak = async (messageId) =>
  (await call('POST', `/api/messages/${messageId}/speech`, { timeout: SPEECH_TIMEOUT_MS })).blob()

/** The device's own view of who is signed in; a sign-in the server no longer knows is forgotten. */
export async function getMe() {
  const me = await request('GET', '/api/me')
  if (!me.signed_in) forget('localStorage', ACCOUNT)
  return me
}

async function signIn(path, details) {
  const { token, forget_guest_token: forgetGuest, me } = await request('POST', path, details)
  save('localStorage', ACCOUNT, token)
  if (forgetGuest) forget('localStorage', GUEST) // the guest is now part of the account
  return me
}

export const register = (details) => signIn('/api/auth/register', details)
export const login = (details) => signIn('/api/auth/login', details)

export async function logout() {
  try {
    await request('POST', '/api/auth/logout')
  } finally {
    forget('localStorage', ACCOUNT) // signed out on this device even if the server cannot be reached
  }
}

export async function deleteAccount(password) {
  await request('DELETE', '/api/account', { password })
  forget('localStorage', ACCOUNT)
}

export const rateAnswer = (messageId, rating, comment) =>
  request('PUT', `/api/messages/${messageId}/feedback`, { rating, comment })
export const removeRating = (messageId) => request('DELETE', `/api/messages/${messageId}/feedback`)

export const listChats = () => request('GET', '/api/conversations')
export const openChat = (id) => request('GET', `/api/conversations/${id}`)
export const deleteChat = (id) => request('DELETE', `/api/conversations/${id}`)
export const deleteAllChats = () => request('DELETE', '/api/conversations')

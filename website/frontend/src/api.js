const TIMEOUT_MS = 90_000 // a follow-up makes the model work twice
const SPEECH_TIMEOUT_MS = 620_000 // a little over the server's: speaking takes minutes on a busy GPU

export class ApiError extends Error {
  constructor(status, detail) {
    super(`HTTP ${status}`)
    this.status = status
    this.detail = detail // what the server said was wrong
  }
}

async function detailOf(response) {
  try {
    return (await response.json()).detail
  } catch {
    return undefined
  }
}

/** The browser sends the cookies that say who is asking: the API is on the page's own address. */
export async function request(method, path, body) {
  const response = await fetch(path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(TIMEOUT_MS),
  })
  if (!response.ok) throw new ApiError(response.status, await detailOf(response))
  return response.status === 204 ? null : response.json()
}

export async function askQuestion({ question, language, conversationId, inputMode }) {
  try {
    return await request('POST', '/api/chat', {
      question,
      language,
      input_mode: inputMode,
      conversation_id: conversationId ?? undefined,
    })
  } catch (error) {
    // The conversation is gone, or belongs to someone who has since signed out: start a new one
    if (error.status === 404 && conversationId) return askQuestion({ question, language, inputMode })
    throw error
  }
}

async function audioRequest(path, options) {
  const response = await fetch(path, { method: 'POST', signal: AbortSignal.timeout(SPEECH_TIMEOUT_MS), ...options })
  if (!response.ok) throw new ApiError(response.status)
  return response
}

/** The words of a recording. */
export const transcribe = async (recording, language) =>
  (await audioRequest(`/api/speech/transcribe?language=${language}`, {
    headers: { 'Content-Type': recording.type || 'application/octet-stream' },
    body: recording,
  })).json()

/** An answer read aloud. */
export const speak = async (messageId) => (await audioRequest(`/api/messages/${messageId}/speech`)).blob()

export const getMe = () => request('GET', '/api/me')
export const register = (details) => request('POST', '/api/auth/register', details)
export const login = (details) => request('POST', '/api/auth/login', details)
export const logout = () => request('POST', '/api/auth/logout')
export const deleteAccount = (password) => request('DELETE', '/api/account', { password })

export const rateAnswer = (messageId, rating, comment) =>
  request('PUT', `/api/messages/${messageId}/feedback`, { rating, comment })
export const removeRating = (messageId) => request('DELETE', `/api/messages/${messageId}/feedback`)

export const listChats = () => request('GET', '/api/conversations')
export const openChat = (id) => request('GET', `/api/conversations/${id}`)
export const deleteChat = (id) => request('DELETE', `/api/conversations/${id}`)
export const deleteAllChats = () => request('DELETE', '/api/conversations')

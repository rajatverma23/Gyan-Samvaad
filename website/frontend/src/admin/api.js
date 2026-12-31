import { request } from '../api.js'

export const listUnanswered = (handled) => request('GET', `/api/admin/unanswered?handled=${handled}`)
export const listDownVoted = (handled) => request('GET', `/api/admin/downvoted?handled=${handled}`)
export const markHandled = (messageId, handled) => request('POST', '/api/admin/handled', { message_id: messageId, handled })

export const listBooks = () => request('GET', '/api/admin/books')
export const findEntries = (filters) => request('GET', `/api/admin/entries?${new URLSearchParams(filters)}`)
export const readEntry = (id) => request('GET', `/api/admin/entries/${id}`)
export const saveEntry = (id, fields) =>
  id ? request('PUT', `/api/admin/entries/${id}`, fields) : request('POST', '/api/admin/entries', fields)

export const exportUrl = (what, kind) => `/api/admin/export/${what}.${kind}`

/** What to tell the admin when a request fails. */
export function explain(error) {
  if (error.status === 401 || error.status === 403) return 'You are no longer signed in as an admin.'
  // The server's own words, or which field it could not accept
  if (typeof error.detail === 'string') return error.detail
  if (Array.isArray(error.detail)) return `Check: ${error.detail.map((d) => d.loc.at(-1)).join(', ')}.`
  return 'Something went wrong. Please try again.'
}

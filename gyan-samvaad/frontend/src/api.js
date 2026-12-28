const TIMEOUT_MS = 90_000 // a follow-up makes the model work twice

export async function askQuestion({ question, language, conversationId }) {
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, language, conversation_id: conversationId ?? undefined }),
    signal: AbortSignal.timeout(TIMEOUT_MS),
  })
  // The server no longer knows this conversation: start a new one
  if (response.status === 404 && conversationId) return askQuestion({ question, language })
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return response.json()
}

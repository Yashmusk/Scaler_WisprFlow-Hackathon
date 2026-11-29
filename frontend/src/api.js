async function req(path, opts = {}) {
  const r = await fetch(`/api${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  })
  const data = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`)
  return data
}

export const api = {
  health: () => req('/health'),
  curriculum: () => req('/curriculum'),
  turn: (body) => req('/turn', { method: 'POST', body }),
  dashboard: () => req('/dashboard'),
  reviewWord: (id, approve, dialect) => req(`/new-words/${id}`, { method: 'POST', body: { approve, dialect } }),
}

// Chintu's voice: browser text-to-speech in Hindi. Emojis are stripped so they aren't read aloud.
export function speak(text) {
  if (!('speechSynthesis' in window)) return
  speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text.replace(/\p{Extended_Pictographic}|[“”]/gu, ''))
  u.lang = 'hi-IN'
  u.rate = 0.9
  u.pitch = 1.3
  const voice = speechSynthesis.getVoices().find((v) => v.lang?.startsWith('hi'))
  if (voice) u.voice = voice
  speechSynthesis.speak(u)
}

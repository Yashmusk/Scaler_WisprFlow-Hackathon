// Chintu's voice. First choice: free neural voices from the server (/api/tts, no key). If that is off, offline or the
// child picked "my device", the browser's own text-to-speech (free, no key) is used. It picks the most natural, young-sounding voice the device has
// for the child's language: "Natural"/"Online" voices (Microsoft Edge) first, then Google voices, then the rest, and a
// bright female voice with a raised pitch sounds the most child-like. Falls back to a Hindi voice, then the default.
// Emojis are stripped so they aren't read aloud.
const BRIGHT = /swara|neerja|heera|kalpana|hemkala|pallavi|aarti|ananya|shruti|sapna|vani|jenny|aria|sonia|ana\b|zira|female/i

const score = (v) =>
  (/natural|online/i.test(v.name) ? 6 : 0) + (/google/i.test(v.name) ? 3 : 0) + (BRIGHT.test(v.name) ? 2 : 0) + (v.localService ? 0 : 1)

function pickVoice(tts) {
  const voices = speechSynthesis.getVoices()
  const primary = tts.split('-')[0]
  const best = (list) => list.sort((a, b) => score(b) - score(a))[0]
  const exact = voices.filter((v) => v.lang?.replace('_', '-') === tts)
  const same = voices.filter((v) => v.lang?.startsWith(primary))
  const hindi = voices.filter((v) => v.lang?.startsWith('hi'))
  return best(exact) || best(same) || best(hindi) || null
}

const VOICE_KEY = 'bolona.voice'   // 'cub' (default) | 'calm' | 'man' | 'device'
export const getVoiceStyle = () => localStorage.getItem(VOICE_KEY) || 'cub'
export const setVoiceStyle = (v) => localStorage.setItem(VOICE_KEY, v)

const clean = (text) => text.replace(/\p{Extended_Pictographic}|[“”·]/gu, ' ')
let serverDownUntil = 0
let player = null
let chain = Promise.resolve()
let gen = 0   // bumped on every cancel so stale queued audio is dropped
const cache = new Map()

function speakDevice(text, tts, queue) {
  if (!('speechSynthesis' in window) || !text) return
  if (!queue) speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(clean(text))
  const voice = pickVoice(tts)
  if (voice) { u.voice = voice; u.lang = voice.lang } else u.lang = tts
  u.rate = 1.0
  u.pitch = 1.3   // a little higher: a friendly cub, not a news reader
  speechSynthesis.speak(u)
}

async function fetchAudio(text, tts, style) {
  const key = `${style}|${tts}|${text}`
  if (cache.has(key)) return cache.get(key)
  const r = await fetch('/api/tts', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, lang: tts, style }) })
  if (!r.ok) throw new Error('tts ' + r.status)
  const url = URL.createObjectURL(await r.blob())
  if (cache.size > 40) cache.delete(cache.keys().next().value)
  cache.set(key, url)
  return url
}

function playUrl(url) {
  return new Promise((resolve) => {
    player = new Audio(url)
    player.onended = player.onerror = () => resolve()
    player.play().catch(() => resolve())
  })
}

export function speak(text, tts = 'hi-IN', { queue = false } = {}) {
  if (!text) return
  const style = getVoiceStyle()
  if (style === 'device' || Date.now() < serverDownUntil) return speakDevice(text, tts, queue)
  if (!queue) stopSpeaking()
  const mine = gen
  const line = clean(text).trim()
  chain = chain.then(async () => {
    if (mine !== gen) return
    try {
      const url = await fetchAudio(line, tts, style)
      if (mine === gen) await playUrl(url)
    } catch {
      serverDownUntil = Date.now() + 60000   // service unavailable: use the device voice for a minute
      if (mine === gen) speakDevice(text, tts, true)
    }
  })
}

export function stopSpeaking() {
  gen += 1
  chain = Promise.resolve()
  if (player) { player.pause(); player = null }
  if ('speechSynthesis' in window) speechSynthesis.cancel()
}

// Chintu's voice: the browser's text-to-speech (free, no key). It picks the most natural, young-sounding voice the device has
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

export function speak(text, tts = 'hi-IN', { queue = false } = {}) {
  if (!('speechSynthesis' in window) || !text) return
  if (!queue) speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text.replace(/\p{Extended_Pictographic}|[“”·]/gu, ' '))
  const voice = pickVoice(tts)
  if (voice) { u.voice = voice; u.lang = voice.lang } else u.lang = tts
  u.rate = 1.0
  u.pitch = 1.3   // a little higher: a friendly cub, not a news reader
  speechSynthesis.speak(u)
}

export const stopSpeaking = () => 'speechSynthesis' in window && speechSynthesis.cancel()

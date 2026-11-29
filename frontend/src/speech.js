// Chintu's voice: the browser's text-to-speech, in the child's language when the device has a voice for it
// (falls back to a Hindi voice, then the default). Emojis are stripped so they aren't read aloud.
export function speak(text, tts = 'hi-IN', { queue = false } = {}) {
  if (!('speechSynthesis' in window) || !text) return
  if (!queue) speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text.replace(/\p{Extended_Pictographic}|[“”·]/gu, ' '))
  const voices = speechSynthesis.getVoices()
  const primary = tts.split('-')[0]
  const voice =
    voices.find((v) => v.lang?.replace('_', '-') === tts) ||
    voices.find((v) => v.lang?.startsWith(primary)) ||
    voices.find((v) => v.lang?.startsWith('hi'))
  if (voice) { u.voice = voice; u.lang = voice.lang } else u.lang = tts
  u.rate = 0.92
  u.pitch = 1.35
  speechSynthesis.speak(u)
}

export const stopSpeaking = () => 'speechSynthesis' in window && speechSynthesis.cancel()

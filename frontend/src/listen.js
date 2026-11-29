// Free, key-less speech input using the browser's own speech recognition (Chrome / Edge / Android).
// It lets children talk to Chintu even when no Gemini/Groq/Wispr key is set. Returns the transcript text.
const SR = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null

export const canListen = () => !!SR

export function startListening({ lang = 'hi-IN', maxMs = 8000 } = {}) {
  const rec = new SR()
  rec.lang = lang
  rec.interimResults = false
  rec.maxAlternatives = 1
  let text = ''
  let timer
  const done = new Promise((resolve, reject) => {
    rec.onresult = (e) => { text = Array.from(e.results).map((r) => r[0].transcript).join(' ') }
    rec.onerror = (e) => {
      clearTimeout(timer)
      if (e.error === 'no-speech' || e.error === 'aborted') resolve('')
      else { const err = new Error(e.error === 'not-allowed' ? 'Microphone blocked' : `Speech error: ${e.error}`); err.name = e.error === 'not-allowed' ? 'NotAllowedError' : 'Error'; reject(err) }
    }
    rec.onend = () => { clearTimeout(timer); resolve(text.trim()) }
  })
  rec.start()
  timer = setTimeout(() => rec.stop(), maxMs)
  return { stop: () => rec.stop(), done }
}

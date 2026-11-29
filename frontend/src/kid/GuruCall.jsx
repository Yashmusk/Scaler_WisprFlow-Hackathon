import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'
import { canListen, startListening } from '../listen'
import { startRecording } from '../recorder'
import { speak, stopSpeaking } from '../speech'

// Simulated phone call: Chintu "rings" a grandparent, asks what they call classroom words, and learns them.
export default function GuruCall({ kid, elder, classId, langs, mock, onEnd }) {
  const [phase, setPhase] = useState('ringing')     // ringing -> live -> ended
  const [call, setCall] = useState(null)            // { queue, step, item }
  const [chat, setChat] = useState([])
  const [busy, setBusy] = useState(false)
  const [rec, setRec] = useState(null)
  const [typed, setTyped] = useState('')
  const [secs, setSecs] = useState(0)
  const [error, setError] = useState('')
  const [learned, setLearned] = useState([])
  const chatEnd = useRef(null)
  const browserVoice = mock && canListen()
  const tts = (langs.find((l) => l.code === elder.language) || { tts: 'hi-IN' }).tts

  useEffect(() => {
    let alive = true
    const t = setTimeout(async () => {
      try {
        const s = await api.guruStart({ child_id: kid.id, elder_id: elder.id, class_id: classId || null })
        if (!alive) return
        setCall({ queue: s.queue, step: s.step, item: s.item }); setPhase('live')
        setChat([{ who: 'chintu', text: s.say }]); speak(s.say, tts)
      } catch (e) { setError(e.message); setPhase('ended') }
    }, 2600)
    return () => { alive = false; clearTimeout(t); stopSpeaking() }
  }, [kid.id, elder.id, classId, tts])

  useEffect(() => {
    if (phase !== 'live') return
    const i = setInterval(() => setSecs((s) => s + 1), 1000)
    return () => clearInterval(i)
  }, [phase])

  useEffect(() => { chatEnd.current?.scrollTo({ top: 1e6, behavior: 'smooth' }) }, [chat])

  async function reply({ audio_b64, text }) {
    setBusy(true); setError('')
    try {
      const r = await api.guruTurn({ child_id: kid.id, elder_id: elder.id, class_id: classId || null, queue: call.queue, step: call.step, tries: call.tries || 0, audio_b64, text })
      setChat((c) => [...c, { who: 'elder', text: r.heard || '…' }, { who: 'chintu', text: r.say }])
      if (r.match.word) setLearned((l) => [...l, r.match.word])
      speak(r.say, tts)
      if (r.done) setPhase('ended'); else setCall({ ...call, step: r.step, item: r.item, tries: r.tries })
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  async function toggleMic() {
    if (rec) { rec.stop(); return }
    try {
      stopSpeaking()
      if (browserVoice) {
        const t = startListening({ lang: tts })
        setRec(t)
        const text = await t.done
        setRec(null)
        if (text) await reply({ text }); else setError("Couldn't hear that, try again 🎤")
        return
      }
      const r = await startRecording({ maxMs: 8000 })
      setRec(r)
      const audio = await r.done
      setRec(null)
      await reply({ audio_b64: audio })
    } catch (e) { setRec(null); setError(e.name === 'NotAllowedError' ? 'Please allow the microphone 🎤' : e.message) }
  }

  const clock = `${String(Math.floor(secs / 60)).padStart(2, '0')}:${String(secs % 60).padStart(2, '0')}`

  return (
    <div className="call">
      <div className="call-head">
        <span className="demo-tag">Demo call · simulated</span>
        {phase === 'ringing' && <h2>Calling {elder.name}…</h2>}
        {phase === 'live' && <h2>On call with {elder.name} <small>{clock}</small></h2>}
        {phase === 'ended' && <h2>Call ended 💛</h2>}
      </div>

      <div className={`call-people ${phase}`}>
        <div className="person"><Chintu mood={phase === 'ringing' ? 'wave' : 'happy'} talking={busy || phase === 'ringing'} size={130} /><span>Chintu</span></div>
        <div className="call-line" />
        <div className="person"><div className="elder-face">{elder.relation.startsWith('Dad') || elder.relation.startsWith('Nan') ? '👵' : '🧓'}</div><span>{elder.name}</span></div>
      </div>

      {phase === 'ringing' && <div className="ringing-dots"><i /><i /><i /></div>}

      {phase !== 'ringing' && (
        <div className="chat call-chat" ref={chatEnd}>
          {chat.map((m, i) => (
            <div key={i} className={`bubble ${m.who === 'chintu' ? 'chintu' : 'child'} pop`}>
              {m.who === 'elder' && <span className="tag">{elder.name}</span>}{m.text}
            </div>
          ))}
        </div>
      )}

      {error && <div className="error">{error}</div>}

      {phase === 'live' && call?.item && (
        <div className="controls">
          <div className="ask-card"><span>{call.item.emoji}</span><b>{call.item.textbook}</b><small>{call.item.meaning}</small></div>
          <p className="hint">{mock && !browserVoice ? `${elder.name} answers here (type what they say):` : rec ? 'Listening…' : `Hold the phone to ${elder.name}, then tap the mic`}</p>
          {(!mock || browserVoice) && <button className={`mic ${rec ? 'on' : ''}`} onClick={toggleMic} disabled={busy}>{busy ? '…' : rec ? '■' : '🎤'}</button>}
          <form className="typed" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) { reply({ text: typed }); setTyped('') } }}>
            <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={`What does ${elder.name} call it?`} disabled={busy} />
          </form>
        </div>
      )}

      {phase === 'ended' && learned.length > 0 && (
        <div className="card soft">Chintu learned from {elder.name}: {learned.map((w) => <span key={w} className="pill">{w}</span>)} — added to your diary! 📖</div>
      )}

      <button className={`btn ${phase === 'ended' ? 'btn-primary' : 'btn-red'} big`} onClick={onEnd}>{phase === 'ended' ? 'Done' : '📵 End call'}</button>
    </div>
  )
}

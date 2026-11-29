import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'
import { Confetti } from '../fx'
import { canListen, startListening } from '../listen'
import { startRecording } from '../recorder'
import { speak, stopSpeaking } from '../speech'

// Sample answers for mock mode (no AI key), so the demo works by tapping.
function suggestions(item, stage, homeWord) {
  if (stage === 'ask') return [item.home_example, item.textbook, '…'].filter(Boolean)
  if (stage === 'explain') return ['🙂 ये तो सबके घर में होता है!']
  if (stage === 'practice') return [item.textbook, homeWord].filter(Boolean)
  if (stage === 'home_word') return [item.home_example, item.textbook].filter(Boolean)
  return []
}

const SUBJECT_EMOJI = { evs: '🌳', science: '🔬', maths: '🔢', all: '🌈' }

export default function Practice({ kid, classId, onClass, mock }) {
  const [items, setItems] = useState([])
  const [qAsk, setQAsk] = useState('')
  const [tts, setTts] = useState('hi-IN')
  const [phase, setPhase] = useState('ring')       // ring (Chintu calls you) -> play
  const [idx, setIdx] = useState(0)
  const [stage, setStage] = useState('ask')
  const [tries, setTries] = useState(0)
  const [homeWord, setHomeWord] = useState(null)
  const [chat, setChat] = useState([])
  const [mood, setMood] = useState('wave')
  const [rec, setRec] = useState(null)
  const [level, setLevel] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [typed, setTyped] = useState('')
  const [stars, setStars] = useState(0)
  const [remembers, setRemembers] = useState([])
  const [party, setParty] = useState(0)
  const chatEnd = useRef(null)

  const item = items[idx]
  const finished = stage === null
  const browserVoice = mock && canListen()   // no key: use the browser's free speech recognition

  useEffect(() => {
    setPhase('ring'); setItems([]); setError('')
    api.items(kid.id, classId).then((r) => { setItems(r.items); setQAsk(r.q_ask); setTts(r.lang.tts) }).catch((e) => setError(e.message))
    return stopSpeaking
  }, [kid.id, kid.language, classId])

  useEffect(() => {
    const el = chatEnd.current
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
  }, [chat])

  const resetRound = () => { setStage('ask'); setTries(0); setHomeWord(null) }

  // Chintu speaks first: the child just picks up the "call", and Chintu greets them by name, with memory.
  async function pickUp() {
    setPhase('play'); setBusy(true); setError('')
    try {
      const g = await api.greet({ child_id: kid.id, class_id: classId || null })
      const i = Math.max(0, items.findIndex((x) => x.id === g.item_id))
      setIdx(i); resetRound(); setRemembers(g.remembers); setMood('wave')
      setChat([{ who: 'chintu', text: g.say }, { who: 'chintu', text: qAsk }])
      speak(g.say, tts); speak(qAsk, tts, { queue: true })
      setTimeout(() => setMood('happy'), 2600)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  function nextWord() {
    const i = (idx + 1) % items.length
    setIdx(i); resetRound(); setMood('happy')
    setChat([{ who: 'chintu', text: qAsk }])
    speak(qAsk, tts)
  }

  async function send({ audio_b64, text }) {
    setBusy(true); setError('')
    try {
      const r = await api.turn({ child_id: kid.id, class_id: classId || null, item_id: item.id, stage, tries, home_word: homeWord, audio_b64, text })
      const kind = r.match.kind
      setChat((c) => [...c, { who: 'child', text: r.heard || '…', kind }, { who: 'chintu', text: r.say }])
      setMood(kind === 'dialect' && stage === 'ask' ? 'confused' : r.outcome === 'mastered' ? 'wow' : 'happy')
      speak(r.say, tts)
      setStage(r.next_stage); setTries(r.tries)
      if (r.home_word) setHomeWord(r.home_word)
      if (r.outcome === 'mastered' || r.outcome === 'knew_textbook') { setStars((s) => s + 1); setParty((p) => p + 1) }
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  async function toggleMic() {
    if (rec) { rec.stop(); return }
    try {
      stopSpeaking()
      if (browserVoice) {
        const r = startListening({ lang: tts })
        setRec(r)
        const text = await r.done
        setRec(null)
        if (text) await send({ text }); else setError("I couldn't hear that. Tap the mic and try again 🎤")
        return
      }
      const r = await startRecording({ onLevel: setLevel })
      setRec(r)
      const audio = await r.done
      setRec(null); setLevel(0)
      await send({ audio_b64: audio })
    } catch (e) {
      setRec(null)
      setError(e.name === 'NotAllowedError' ? 'Please allow the microphone 🎤' : e.message)
    }
  }

  const classPicker = kid.classes.length > 1 && (
    <div className="subject-row">
      {kid.classes.map((c) => (
        <button key={c.id} className={`chip subj ${c.id === classId ? 'on' : ''}`} onClick={() => onClass(c.id)}>
          {SUBJECT_EMOJI[c.subject] || '📚'} {c.name}
        </button>
      ))}
    </div>
  )

  if (error && !items.length) return <div className="card error">{error}</div>
  if (!items.length) return <div className="center"><Chintu mood="sleepy" size={130} /><p>Loading words…</p></div>

  if (phase === 'ring') {
    return (
      <div className="ring-screen">
        {classPicker}
        <div className="ring-wrap">
          <div className="ring-pulse" /><div className="ring-pulse d2" />
          <Chintu mood="wave" size={210} className="float" />
        </div>
        <h2 className="ring-title">Chintu is calling you! 📞</h2>
        <p className="sub">He's waiting to say hello, {kid.name}!</p>
        <button className="btn btn-green big shake" onClick={pickUp}>📞 Pick up!</button>
      </div>
    )
  }

  return (
    <div className="play">
      {party > 0 && <Confetti key={party} />}
      {classPicker}
      <div className="progress">
        <div className="dots">
          {items.map((it, i) => <span key={it.id} className={`dot ${i < idx ? 'done' : i === idx ? 'now' : ''}`} />)}
        </div>
        <div className="stars">⭐ {stars}</div>
      </div>

      {remembers.length > 0 && (
        <div className="remember pop">🧠 Chintu remembers: {remembers.map((w) => <b key={w}>{w}</b>)}</div>
      )}

      <div className="stage">
        <div className="picture" key={item.id} aria-label={item.meaning}><span>{item.emoji}</span></div>
        <Chintu mood={mood} talking={busy || mood === 'wave'} size={150} />
      </div>

      <div className="chat" aria-live="polite" ref={chatEnd}>
        {chat.map((m, i) => (
          <div key={i} className={`bubble ${m.who} ${m.kind || ''} pop`}>
            {m.who === 'child' && m.kind === 'dialect' && <span className="tag">घर का शब्द 🏠</span>}
            {m.who === 'child' && m.kind === 'textbook' && <span className="tag">किताब का शब्द 📘</span>}
            {m.text}
          </div>
        ))}
      </div>

      {error && <div className="error">{error}</div>}

      {finished ? (
        <button className="btn btn-primary big" onClick={nextWord}>Next word ▶</button>
      ) : (
        <div className="controls">
          {(!mock || browserVoice) && (
            <div className="mic-row">
              <div className={`wave ${rec ? 'on' : ''}`} style={{ '--lvl': 0.35 + level }}>
                {Array.from({ length: 7 }, (_, i) => <i key={i} style={{ animationDelay: `${i * 0.08}s` }} />)}
              </div>
              <button className={`mic ${rec ? 'on' : ''}`} onClick={toggleMic} disabled={busy} aria-label={rec ? 'stop' : 'speak'}>
                {busy ? '…' : rec ? '■' : '🎤'}
              </button>
              <div className={`wave ${rec ? 'on' : ''}`} style={{ '--lvl': 0.35 + level }}>
                {Array.from({ length: 7 }, (_, i) => <i key={i} style={{ animationDelay: `${i * 0.08}s` }} />)}
              </div>
            </div>
          )}
          {(!mock || browserVoice) && <p className="hint">{rec ? 'Listening… tap to finish' : 'Tap the mic and talk to Chintu'}</p>}
          {mock && !browserVoice && <p className="hint">Practice mode (no AI key set yet) — tap an answer or type:</p>}
          {mock && !browserVoice && (
            <div className="chips">
              {suggestions(item, stage, homeWord).map((s) => (
                <button key={s} className="chip" disabled={busy} onClick={() => send({ text: s })}>{s}</button>
              ))}
            </div>
          )}
          <form className="typed" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) { send({ text: typed }); setTyped('') } }}>
            <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="…or type / dictate here (Hinglish is fine)" disabled={busy} />
          </form>
        </div>
      )}
    </div>
  )
}

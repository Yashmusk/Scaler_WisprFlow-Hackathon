import { useEffect, useRef, useState } from 'react'
import { api, speak } from './api'
import Chintu from './Chintu'
import { startRecording } from './recorder'

const AVATARS = ['🦁', '🐘', '🦚', '🐒', '🐯', '🐄', '🦜', '🐢']

function useChildId() {
  const [id, setId] = useState(() => localStorage.getItem('bolisetu.child'))
  const choose = (emoji) => {
    const v = `${emoji}-${Math.random().toString(36).slice(2, 6)}`
    localStorage.setItem('bolisetu.child', v)
    setId(v)
  }
  const reset = () => { localStorage.removeItem('bolisetu.child'); setId(null) }
  return [id, choose, reset]
}

// Sample answers for mock mode (no Wispr key yet), so the demo works by tapping.
function suggestions(item, stage, homeWord) {
  const dialect = Object.values(item.dialects).flat().find((w) => w !== item.textbook)
  if (stage === 'ask') return [dialect, item.textbook, 'पता नहीं']
  if (stage === 'explain') return ['अरे, ये तो सबके घर में होता है, ऐसे इस्तेमाल करते हैं!']
  if (stage === 'practice') return [item.textbook, homeWord].filter(Boolean)
  if (stage === 'home_word') return [dialect, 'बरसाती']
  return []
}

export default function Play({ mock }) {
  const [childId, chooseChild, resetChild] = useChildId()
  const [items, setItems] = useState([])
  const [idx, setIdx] = useState(0)
  const [stage, setStage] = useState('ask')
  const [tries, setTries] = useState(0)
  const [homeWord, setHomeWord] = useState(null)
  const [chat, setChat] = useState([])
  const [mood, setMood] = useState('happy')
  const [rec, setRec] = useState(null)
  const [level, setLevel] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [typed, setTyped] = useState('')
  const [stars, setStars] = useState(0)
  const chatEnd = useRef(null)

  const item = items[idx]
  const finished = stage === null

  useEffect(() => {
    api.curriculum().then((c) => setItems(c.chapters.flatMap((ch) => ch.items))).catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    if (!item || !childId) return
    const q = 'ये क्या है?'
    setStage('ask'); setTries(0); setHomeWord(null); setMood('happy')
    setChat([{ who: 'chintu', text: q }])
    speak(q)
  }, [item, childId])

  useEffect(() => {
    const el = chatEnd.current
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
  }, [chat])

  async function send({ audio_b64, text }) {
    setBusy(true); setError('')
    try {
      const r = await api.turn({ child_id: childId, item_id: item.id, stage, tries, home_word: homeWord, audio_b64, text })
      const kind = r.match.kind
      setChat((c) => [...c, { who: 'child', text: r.heard || '…', kind }, { who: 'chintu', text: r.say }])
      setMood(kind === 'dialect' && stage === 'ask' ? 'confused' : r.outcome === 'mastered' ? 'wow' : 'happy')
      speak(r.say)
      setStage(r.next_stage); setTries(r.tries)
      if (r.home_word) setHomeWord(r.home_word)
      if (r.outcome === 'mastered' || r.outcome === 'knew_textbook') setStars((s) => s + 1)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  async function toggleMic() {
    if (rec) {
      rec.stop()
      return
    }
    try {
      speechSynthesis?.cancel()
      const r = await startRecording({ onLevel: setLevel })
      setRec(r)
      const audio = await r.done
      setRec(null); setLevel(0)
      await send({ audio_b64: audio })
    } catch (e) {
      setRec(null)
      setError(e.name === 'NotAllowedError' ? 'माइक की इजाज़त चाहिए 🎤' : e.message)
    }
  }

  if (!childId) {
    return (
      <div className="card pick">
        <Chintu size={110} />
        <h2>नमस्ते! अपना साथी चुनो</h2>
        <div className="avatars">
          {AVATARS.map((a) => (
            <button key={a} className="avatar" onClick={() => chooseChild(a)} aria-label={`choose ${a}`}>{a}</button>
          ))}
        </div>
      </div>
    )
  }
  if (!item) return <div className="card">{error || 'लोड हो रहा है…'}</div>

  return (
    <div className="play">
      <div className="topbar">
        <button className="me" onClick={resetChild} title="change player">{childId.split('-')[0]}</button>
        <div className="dots">
          {items.map((it, i) => <span key={it.id} className={`dot ${i < idx ? 'done' : i === idx ? 'now' : ''}`} />)}
        </div>
        <div className="stars">⭐ {stars}</div>
      </div>

      <div className="stage">
        <div className="picture" aria-label={item.meaning}>{item.emoji}</div>
        <div className="chintu-wrap"><Chintu mood={mood} talking={busy} /></div>
      </div>

      <div className="chat" aria-live="polite" ref={chatEnd}>
        {chat.map((m, i) => (
          <div key={i} className={`bubble ${m.who} ${m.kind || ''}`}>
            {m.who === 'child' && m.kind === 'dialect' && <span className="tag">घर का शब्द 🏠</span>}
            {m.who === 'child' && m.kind === 'textbook' && <span className="tag">किताब का शब्द 📘</span>}
            {m.text}
          </div>
        ))}
      </div>

      {error && <div className="error">{error}</div>}

      {finished ? (
        <button className="next" onClick={() => setIdx((i) => (i + 1) % items.length)}>अगला ▶</button>
      ) : (
        <div className="controls">
          {!mock && (
            <button
              className={`mic ${rec ? 'on' : ''}`}
              onClick={toggleMic}
              disabled={busy}
              style={{ '--lvl': level }}
              aria-label={rec ? 'stop' : 'speak'}
            >
              {busy ? '…' : rec ? '■' : '🎤'}
            </button>
          )}
          {mock && <p className="mock-note">Mock mode — no Wispr key yet. Tap an answer or type:</p>}
          {mock && (
            <div className="chips">
              {suggestions(item, stage, homeWord).map((s) => (
                <button key={s} className="chip" disabled={busy} onClick={() => send({ text: s })}>{s}</button>
              ))}
            </div>
          )}
          <form className="typed" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) { send({ text: typed }); setTyped('') } }}>
            <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="या यहाँ लिखो…" disabled={busy} />
          </form>
        </div>
      )}
    </div>
  )
}

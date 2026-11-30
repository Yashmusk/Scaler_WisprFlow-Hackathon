import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'
import { Confetti } from '../fx'
import { canListen, startListening } from '../listen'
import { startRecording } from '../recorder'
import { speak, stopSpeaking } from '../speech'
import Practice from './Practice'

const SUBJECT_EMOJI = { evs: '🌳', science: '🔬', maths: '🔢', all: '🌈' }

export const waLink = (phone, text) => {
  const d = (phone || '').replace(/\D/g, '')
  const num = d.length === 10 ? `91${d}` : d
  return `https://wa.me/${num}?text=${encodeURIComponent(text)}`
}

// Shown when a child says something worrying. Chintu has already answered kindly; this helps a grown-up find out, now.
function SafetyCard({ info, kidToken, onClose }) {
  const link = `${location.origin}/parent/${kidToken}`
  return (
    <div className="safety card pop" role="alertdialog">
      <Chintu mood="happy" size={90} />
      <h3>💛 Let's tell a grown-up</h3>
      <p>Chintu is here with you. Please talk to someone you trust right now.</p>
      <div className="helplines">
        {info.helplines.map((h) => <a key={h.number} className="btn btn-red small" href={`tel:${h.number}`}>📞 {h.name} {h.number}</a>)}
      </div>
      <p className="sub">Send a message to your family:</p>
      <div className="helplines">
        {info.family.map((f, i) => {
          const msg = `${f.text}\n${link}`
          return f.phone
            ? <a key={i} className="btn btn-green small" href={waLink(f.phone, msg)} target="_blank" rel="noopener noreferrer">💬 Tell {f.name || 'family'}</a>
            : <button key={i} className="btn btn-green small" onClick={() => (navigator.share ? navigator.share({ text: msg }).catch(() => {}) : window.open(waLink('', msg), '_blank', 'noopener'))}>📤 Tell {f.name || 'a grown-up'}</button>
        })}
      </div>
      <button className="btn btn-ghost" onClick={onClose}>OK</button>
    </div>
  )
}

export default function Chat({ kid, classId, onClass, mock, t, onGames }) {
  const [data, setData] = useState(null)
  const [phase, setPhase] = useState('ring')
  const [idx, setIdx] = useState(0)
  const [step, setStep] = useState(0)
  const [tries, setTries] = useState(0)
  const [homeWord, setHomeWord] = useState(null)
  const [done, setDone] = useState(false)
  const [blocked, setBlocked] = useState(false)
  const [chat, setChat] = useState([])
  const [mood, setMood] = useState('wave')
  const [rec, setRec] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [typed, setTyped] = useState('')
  const [remembers, setRemembers] = useState([])
  const [toast, setToast] = useState(null)
  const [party, setParty] = useState(0)
  const [safety, setSafety] = useState(null)
  const chatEnd = useRef(null)

  const browserVoice = mock && canListen()
  const tts = data?.lang.tts || 'hi-IN'
  const item = data?.items[idx]

  useEffect(() => {
    setPhase('ring'); setData(null); setError(''); setBlocked(false)
    api.items(kid.id, classId).then(setData).catch((e) => setError(e.message))
    return stopSpeaking
  }, [kid.id, kid.language, classId])

  useEffect(() => { chatEnd.current?.scrollTo({ top: 1e6, behavior: 'smooth' }) }, [chat])

  const say = (text, queue = false) => speak(text, tts, { queue })
  const reset = () => { setStep(0); setTries(0); setHomeWord(null); setDone(false) }

  async function openTopic(i) {
    const it = data.items[i]
    setIdx(i); reset()
    const s = await api.chatStart({ child_id: kid.id, class_id: classId || null, item_id: it.id })
    setChat((c) => [...c, { who: 'chintu', text: s.say }])
    if (s.blocked) { setBlocked(true); setMood('sleepy'); setDone(true) } else setMood('happy')
    say(s.spoken || s.say, true)
  }

  // Chintu calls first: the child picks up, Chintu greets them (remembering them), then starts a topic.
  async function pickUp() {
    setPhase('play'); setBusy(true); setError('')
    try {
      const g = await api.greet({ child_id: kid.id, class_id: classId || null })
      setRemembers(g.remembers || [])
      setChat([{ who: 'chintu', text: g.say }])
      say(g.spoken || g.say)
      if (g.blocked || !g.item_id) { setBlocked(true); setMood('sleepy'); setDone(true); return }
      setMood('wave')
      await openTopic(Math.max(0, data.items.findIndex((x) => x.id === g.item_id)))
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  async function send({ audio_b64, text, typed: wasTyped }) {
    setBusy(true); setError('')
    try {
      const r = await api.chatTurn({ child_id: kid.id, class_id: classId || null, item_id: item.id, step, tries, home_word: homeWord, audio_b64, text, typed: !!wasTyped })
      if (r.blocked) { setChat((c) => [...c, { who: 'chintu', text: r.say }]); setBlocked(true); setDone(true); setMood('sleepy'); say(r.spoken || r.say); return }
      setChat((c) => [...c, { who: 'child', text: r.heard || '…' }, { who: 'chintu', text: r.say }])
      say(r.spoken || r.say)
      setStep(r.step); setTries(r.tries); setHomeWord(r.home_word || null); setDone(r.done)
      if (r.safety) { setSafety(r.safety); setMood('happy'); return }
      if (r.learned?.length) { setToast(r.learned[0]); setParty((p) => p + 1); setMood('wow'); setTimeout(() => setToast(null), 4200); setTimeout(() => setMood('happy'), 1800) } else setMood('happy')
    } catch (e) { setError(e.message) } finally { setBusy(false) }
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
        if (text) await send({ text }); else setError("सुनाई नहीं दिया। माइक दबाकर फिर बोलो 🎤")
        return
      }
      const r = await startRecording({})
      setRec(r)
      const audio = await r.done
      setRec(null)
      await send({ audio_b64: audio })
    } catch (e) { setRec(null); setError(e.name === 'NotAllowedError' ? 'Please allow the microphone 🎤' : e.message) }
  }

  // Pronunciation: the child says the school word; the same speech recogniser + matcher as practice judges it.
  async function sayWord() {
    if (rec) { rec.stop(); return }
    setError('')
    try {
      stopSpeaking()
      let body
      if (browserVoice) {
        const r = startListening({ lang: tts }); setRec(r)
        const text = await r.done; setRec(null)
        if (!text) { setError("सुनाई नहीं दिया। फिर से बोलो 🎤"); return }
        body = { text }
      } else {
        const r = await startRecording({}); setRec(r)
        const audio = await r.done; setRec(null)
        body = { audio_b64: audio }
      }
      setBusy(true)
      const r = await api.turn({ child_id: kid.id, class_id: classId || null, item_id: item.id, stage: 'ask', tries: 0, ...body })
      setChat((c) => [...c, { who: 'child', text: r.heard || '…' }, { who: 'chintu', text: r.say }])
      say(r.spoken || r.say)
      if (r.match?.kind === 'textbook') { setParty((p) => p + 1); setMood('wow'); setTimeout(() => setMood('happy'), 1800) }
    } catch (e) { setRec(null); setError(e.name === 'NotAllowedError' ? 'Please allow the microphone 🎤' : e.message) } finally { setBusy(false) }
  }

  const jump = async (i) => {
    setError(''); setChat([]); setBusy(true)
    try { await openTopic(i) } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  const revise = () => {
    const olds = data.items.map((x, i) => [x, i]).filter(([x, i]) => x.status === 'mastered' && i !== idx)
    if (olds.length) jump(olds[Math.floor(Math.random() * olds.length)][1])
  }
  const hasOld = data?.items.some((x, i) => x.status === 'mastered' && i !== idx)

  const nextTopic = async () => {
    setError(''); setChat([]); setBusy(true)
    try { await openTopic((idx + 1) % data.items.length) } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  if (error && !data) return <div className="card error">{error}</div>
  if (!data) return <div className="center"><Chintu mood="sleepy" size={130} /><p>Loading…</p></div>
  if (!data.chat_ready) {
    return (
      <>
        <div className="ok-msg">💬 Real conversations in this language need a free Gemini or Groq key. For now, practice mode:</div>
        <Practice kid={kid} classId={classId} onClass={onClass} mock={mock} />
      </>
    )
  }

  const classPicker = kid.classes.length > 1 && (
    <div className="subject-row">
      {kid.classes.map((c) => (
        <button key={c.id} className={`chip subj ${c.id === classId ? 'on' : ''}`} onClick={() => onClass(c.id)}>{SUBJECT_EMOJI[c.subject] || '📚'} {c.name}</button>
      ))}
    </div>
  )

  if (phase === 'ring') {
    return (
      <div className="ring-screen">
        {classPicker}
        <div className="ring-wrap">
          <div className="ring-pulse" /><div className="ring-pulse d2" />
          <Chintu mood="wave" size={210} className="float" />
        </div>
        <h2 className="ring-title">{t('calling')}</h2>
        <p className="sub">{t('wants', { name: kid.name })}</p>
        <button className="btn btn-green big shake" onClick={pickUp}>{t('pickup')}</button>
      </div>
    )
  }

  return (
    <div className="play chatpage">
      {party > 0 && <Confetti key={party} n={30} />}
      {safety && <SafetyCard info={safety} kidToken={kid.guardian_token} onClose={() => setSafety(null)} />}
      {classPicker}
      {data.homework_only && <div className="remember pop">📚 Homework from your teacher first!</div>}
      {remembers.length > 0 && <div className="remember pop">🧠 Chintu remembers: {remembers.map((w) => <b key={w}>{w}</b>)}</div>}

      <div className="stage">
        <div className="picture" key={item?.id}><span>{item?.emoji}</span></div>
        <Chintu mood={mood} talking={busy || mood === 'wave'} size={150} />
      </div>
      {toast && <div className="word-toast pop">🌟 New word for Chintu! <b>{toast.home}</b> = <b>{toast.school}</b></div>}

      <div className="chat chat-tall" aria-live="polite" ref={chatEnd}>
        {chat.map((m, i) => <div key={i} className={`bubble ${m.who} pop`}>{m.text}</div>)}
      </div>

      {error && <div className="error">{error}</div>}

      {done ? (
        <div className="done-row">
          {!blocked && item?.homework?.games?.length > 0 && onGames && <button className="btn btn-green big" onClick={onGames}>🎮 Play the homework game</button>}
          {!blocked && item?.kind !== 'concept' && <button className={`btn ${rec ? 'btn-green' : 'btn-ghost'}`} disabled={busy && !rec} onClick={sayWord}>{rec ? '⏹ Done' : `🎤 Say “${item?.textbook}”`}</button>}
          {!blocked && <button className="btn btn-primary big" disabled={busy} onClick={nextTopic}>{t('newTopic')}</button>}
          {!blocked && hasOld && <button className="btn btn-ghost" disabled={busy} onClick={revise}>🔁 Revise an old word</button>}
        </div>
      ) : (
        <div className="controls">
          {(!mock || browserVoice) && (
            <div className="mic-row">
              <button className={`mic ${rec ? 'on' : ''}`} onClick={toggleMic} disabled={busy} aria-label={rec ? 'stop' : 'speak'}>{busy ? '…' : rec ? '■' : '🎤'}</button>
            </div>
          )}
          <p className="hint">{rec ? t('listening') : (!mock || browserVoice) ? t('hintMic') : 'इस ब्राउज़र में आवाज़ नहीं चलती। बोलने के लिए Chrome या Edge खोलो, या यहाँ लिखकर बात करो:'}</p>
          {mock && !browserVoice && (
            <div className="chips">
              {['हाँ', item?.home_example, item?.textbook].filter(Boolean).map((s) => <button key={s} className="chip" disabled={busy} onClick={() => send({ text: s })}>{s}</button>)}
            </div>
          )}
          <button type="button" className="chip wispr-chip" onClick={() => document.querySelector('.typed input')?.focus()}>🎙 Use Wispr Flow: tap the box, press your Flow key, speak</button>
          <form className="typed" onSubmit={(e) => { e.preventDefault(); if (typed.trim() && !busy) { send({ text: typed, typed: true }); setTyped('') } }}>
            <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={t('typePh')} autoFocus />
          </form>
        </div>
      )}
    </div>
  )
}

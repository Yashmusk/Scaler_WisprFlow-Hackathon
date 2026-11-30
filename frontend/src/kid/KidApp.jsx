import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'
import { Bubbles, Confetti, LangSelect, Logo } from '../fx'
import { stopSpeaking } from '../speech'
import Games from '../games/Games'
import Diary from './Diary'
import Me from './Me'
import Chat from './Chat'
import Settings from './Settings'

const AVATARS = ['🦁', '🐘', '🦚', '🐒', '🐯', '🐄', '🦜', '🐢', '🐼', '🦊']
const KID_KEY = 'bolona.kid'
const CLASS_KEY = 'bolona.class'

function Welcome({ langs, onJoined }) {
  const [name, setName] = useState('')
  const [code, setCode] = useState('')
  const [avatar, setAvatar] = useState(AVATARS[0])
  const [language, setLanguage] = useState('hi')
  const [classLang, setClassLang] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const r = await api.join({ name, class_code: code, avatar, language, class_language: code.trim() ? undefined : classLang || undefined })
      onJoined(r.kid, r.class_id)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="welcome card pop" onSubmit={submit}>
      <Chintu mood="wave" size={170} />
      <h2>नमस्ते दोस्त! मैं <span className="hl">चिंटू</span> हूँ 🐯</h2>
      <p className="sub">आओ, शब्दों के खेल खेलें! पहले अपने बारे में बताओ। <span className="muted">(Tell me about you!)</span></p>

      <label htmlFor="name">तुम्हारा नाम क्या है? <span className="muted">What's your name?</span></label>
      <input id="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" maxLength={40} required />

      <label>अपना साथी चुनो 🐾</label>
      <div className="avatars">
        {AVATARS.map((a) => (
          <button type="button" key={a} className={`avatar ${a === avatar ? 'on' : ''}`} onClick={() => setAvatar(a)} aria-label={`avatar ${a}`}>{a}</button>
        ))}
      </div>

      <label htmlFor="lang">Which boli / language do you speak at home? 🏠</label>
      <LangSelect id="lang" langs={langs} value={language} onChange={setLanguage} />

      <label htmlFor="code">Class code from your teacher <span className="muted">(optional)</span></label>
      <input id="code" className="code-input" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="BOL-XXXX" maxLength={10} />
      <p className="fine">No code? No problem — you can play on your own and join a class later from the Me tab. Chintu talks to you in your home boli and teaches the words of the language used in your class (your teacher sets it).</p>
      {!code.trim() && (
        <>
          <label htmlFor="cl">Language taught at your school 📘 <span className="muted">(optional)</span></label>
          <select id="cl" value={classLang} onChange={(e) => setClassLang(e.target.value)}>
            <option value="">Same as my home language</option>
            {langs.filter((l) => l.level === 'full').map((l) => <option key={l.code} value={l.code}>{l.native} · {l.name}</option>)}
          </select>
        </>
      )}

      {error && <div className="error">{error}</div>}
      <button className="btn btn-primary big" disabled={busy || !name.trim()}>{busy ? '…' : 'चलो शुरू करें! 🚀'}</button>
    </form>
  )
}

export default function KidApp() {
  const [kid, setKid] = useState(null)
  const [classId, setClassId] = useState(() => localStorage.getItem(CLASS_KEY))
  const [tab, setTab] = useState('play')
  const [langs, setLangs] = useState([])
  const [mock, setMock] = useState(false)
  const [loading, setLoading] = useState(true)
  const [offline, setOffline] = useState(false)
  const [feedback, setFeedback] = useState([])   // teacher reviews the child has not seen yet
  const kidId = kid?.id
  useEffect(() => { if (kidId) api.feedback(kidId).then(setFeedback).catch(() => {}) }, [kidId, tab])
  const closeFeedback = () => { const f = feedback[0]; setFeedback((l) => l.slice(1)); if (f) api.feedbackSeen(kidId, f.id).catch(() => {}) }

  useEffect(() => {
    api.languages().then(setLangs).catch(() => setOffline(true))
    api.health().then((h) => setMock(h.mock_mode)).catch(() => setOffline(true))
    const id = localStorage.getItem(KID_KEY)
    if (!id) { setLoading(false); return }
    api.kid(id).then(setKid).catch(() => localStorage.removeItem(KID_KEY)).finally(() => setLoading(false))
  }, [])

  const pickClass = useCallback((id) => {
    setClassId(id)
    if (id) localStorage.setItem(CLASS_KEY, id); else localStorage.removeItem(CLASS_KEY)
  }, [])

  // Keep a valid class selected once the profile is known (none at all for children playing solo).
  useEffect(() => {
    if (!kid || kid.classes.some((c) => c.id === classId)) return
    pickClass(kid.classes[0]?.id ?? null)
  }, [kid, classId, pickClass])

  const joined = (k, cid) => { localStorage.setItem(KID_KEY, k.id); setKid(k); pickClass(cid); setTab('play') }
  const leave = () => { stopSpeaking(); localStorage.removeItem(KID_KEY); localStorage.removeItem(CLASS_KEY); setKid(null) }
  const nav = (t) => { stopSpeaking(); setTab(t) }

  return (
    <div className="kid-shell">
      <Bubbles />
      {feedback.length > 0 && (
        <div className="modal-back">
          <Confetti n={36} />
          <div className="modal card pop" role="dialog" aria-label="message from your teacher">
            <Chintu mood="wow" size={110} />
            <h2>💌 टीचर का संदेश</h2>
            <p className="sub">{feedback[0].teacher} · {feedback[0].title}</p>
            <div className="big-stars">{'⭐'.repeat(feedback[0].stars)}</div>
            {feedback[0].teacher_note && <div className="quote">“{feedback[0].teacher_note}”</div>}
            <button className="btn btn-primary big" onClick={closeFeedback}>धन्यवाद! 🙏</button>
          </div>
        </div>
      )}
      <header className="kid-top">
        <Logo />
        {kid && <button className="me-chip" onClick={() => nav('me')} aria-label="my profile"><span>{kid.avatar}</span>{kid.name} · ⭐ {kid.points?.total ?? 0}</button>}
      </header>

      {offline && <div className="error wide">Can't reach the server. Start it with <code>docker compose up</code>.</div>}

      <main className="kid-main">
        {loading ? (
          <div className="center"><Chintu mood="sleepy" size={140} /><p>Waking Chintu up…</p></div>
        ) : !kid ? (
          <Welcome langs={langs} onJoined={joined} />
        ) : tab === 'play' ? (
          <Chat kid={kid} classId={classId} onClass={pickClass} mock={mock} />
        ) : tab === 'games' ? (
          <Games kid={kid} classId={classId} onTalk={() => nav('play')} onPoints={() => api.kid(kid.id).then(setKid).catch(() => {})} />
        ) : tab === 'diary' ? (
          <Diary kid={kid} />
        ) : tab === 'settings' ? (
          <Settings kid={kid} onLeave={leave} />
        ) : (
          <Me kid={kid} langs={langs} mock={mock} classId={classId} onKid={setKid} onClass={pickClass} onLeave={leave} />
        )}
      </main>

      {kid && (
        <nav className="kid-nav" aria-label="main">
          {[['play', '🗣️', 'बातें'], ['games', '🎲', 'खेल'], ['diary', '📖', 'डायरी'], ['me', '🌈', 'मैं'], ['settings', '⚙️', 'सेटिंग']].map(([id, emoji, label]) => (
            <button key={id} className={tab === id ? 'on' : ''} onClick={() => nav(id)}>
              <span className="nav-emoji">{emoji}</span>{label}
            </button>
          ))}
        </nav>
      )}
    </div>
  )
}

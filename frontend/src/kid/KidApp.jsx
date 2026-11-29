import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'
import { Bubbles, LangSelect, Logo } from '../fx'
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
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const r = await api.join({ name, class_code: code, avatar, language })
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
      <h2>Hi friend! I'm <span className="hl">Chintu</span> 🐯</h2>
      <p className="sub">Let's play word games together. Tell me about you!</p>

      <label htmlFor="name">What's your name?</label>
      <input id="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" maxLength={40} required />

      <label>Pick your buddy</label>
      <div className="avatars">
        {AVATARS.map((a) => (
          <button type="button" key={a} className={`avatar ${a === avatar ? 'on' : ''}`} onClick={() => setAvatar(a)} aria-label={`avatar ${a}`}>{a}</button>
        ))}
      </div>

      <label htmlFor="lang">Which boli / language do you speak at home?</label>
      <LangSelect id="lang" langs={langs} value={language} onChange={setLanguage} />

      <label htmlFor="code">Class code from your teacher <span className="muted">(optional)</span></label>
      <input id="code" className="code-input" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="BOL-XXXX" maxLength={10} />
      <p className="fine">No code? No problem — you can play on your own and join a class later from the Me tab.</p>

      {error && <div className="error">{error}</div>}
      <button className="btn btn-primary big" disabled={busy || !name.trim()}>{busy ? '…' : "Let's go! 🚀"}</button>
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
          <Games kid={kid} classId={classId} onPoints={() => api.kid(kid.id).then(setKid).catch(() => {})} />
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
          {[['play', '🗣️', 'Talk'], ['games', '🎲', 'Games'], ['diary', '📖', 'Diary'], ['me', '🌈', 'Me'], ['settings', '⚙️', 'Settings']].map(([id, emoji, label]) => (
            <button key={id} className={tab === id ? 'on' : ''} onClick={() => nav(id)}>
              <span className="nav-emoji">{emoji}</span>{label}
            </button>
          ))}
        </nav>
      )}
    </div>
  )
}

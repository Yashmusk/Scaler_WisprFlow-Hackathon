import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'
import FlowTip from '../FlowTip'
import { Bubbles, Confetti, LangSelect, Logo } from '../fx'
import { LANG_TILES, makeT } from '../i18n'
import { speak, stopSpeaking } from '../speech'
import Games from '../games/Games'
import Diary from './Diary'
import Me from './Me'
import Chat from './Chat'
import Settings from './Settings'

const AVATARS = ['🦁', '🐘', '🦚', '🐒', '🐯', '🐄', '🦜', '🐢', '🐼', '🦊']
const KID_KEY = 'bolona.kid'
const CLASS_KEY = 'bolona.class'
const UI_KEY = 'bolona.ui'
const LAST_CODE = 'bolona.lastcode'   // kept after "switch player", so a shared phone shows the class list again

// First screen: no reading needed. Chintu says hello and the child taps their language (each in its own script).
function LanguagePick({ onPick }) {
  const [picked, setPicked] = useState(null)
  function pick(l) {
    setPicked(l.code)
    speak(makeT(l.code)('hello'), l.tts)
    setTimeout(() => onPick(l.code), 900)
  }
  return (
    <div className="langpick card pop">
      <Chintu mood="wave" talking={!!picked} size={190} />
      <div className="bubble chintu hello-bubble">👋 Hello! · नमस्ते! · નમસ્તે! · হ্যালো! · வணக்கம்!</div>
      <h2>Choose your language <span className="muted">· अपनी भाषा चुनो</span></h2>
      <div className="lang-grid">
        {LANG_TILES.map((l) => (
          <button key={l.code} type="button" className={`lang-tile ${picked === l.code ? 'on' : ''}`} onClick={() => pick(l)} disabled={!!picked}>
            <b>{l.native}</b><small>{l.name}</small>
          </button>
        ))}
      </div>
      <p className="fine">🔊 Tap your language. Chintu will say hello!</p>
    </div>
  )
}

function Welcome({ langs, ui, t, onChangeLang, onJoined }) {
  const [name, setName] = useState('')
  const [code, setCode] = useState(() => localStorage.getItem(LAST_CODE) || '')
  const [avatar, setAvatar] = useState(AVATARS[0])
  const [language, setLanguage] = useState(ui)
  const [classLang, setClassLang] = useState('')
  const [consent, setConsent] = useState(false)
  const [roster, setRoster] = useState(null)
  const [demoOk, setDemoOk] = useState(false)
  const [notice] = useState(() => { const n = sessionStorage.getItem('bolona.notice'); sessionStorage.removeItem('bolona.notice'); return n })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  // Classroom mode: typing a class code shows who is already in the class, so children on one shared phone just tap their name.
  useEffect(() => {
    const c = code.trim()
    if (c.length < 8) { setRoster(null); return }
    const timer = setTimeout(() => api.roster(c).then(setRoster).catch(() => setRoster(null)), 350)
    return () => clearTimeout(timer)
  }, [code])

  async function submit(e) {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const r = await api.join({ name, class_code: code, avatar, language, consent, class_language: code.trim() ? undefined : classLang || undefined })
      if (code.trim()) localStorage.setItem(LAST_CODE, code.trim())
      onJoined(r.kid, r.class_id)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function pick(s) {
    setBusy(true); setError('')
    try {
      const k = await api.kid(s.id)
      localStorage.setItem(LAST_CODE, code.trim())
      onJoined(k, roster.class.id)
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  async function demo() {
    setBusy(true); setError('')
    try {
      const d = await api.demoSeed(); setCode(d.code); setDemoOk(true)
      setTimeout(() => { const el = document.getElementById('name'); el?.scrollIntoView({ behavior: 'smooth', block: 'center' }); el?.focus() }, 150)
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return (
    <form className="welcome card pop" onSubmit={submit}>
      <button type="button" className="chip lang-back" onClick={onChangeLang}>{t('changeLang')}</button>
      <Chintu mood="wave" size={160} />
      <h2>{t('hello')}</h2>
      {notice && <div className="card error">{notice}</div>}
      <p className="sub">{t('sub')}</p>

      <label htmlFor="code">{t('classCode')} <span className="muted">· {t('optional')}</span></label>
      <input id="code" className="code-input" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="BOL-XXXX" maxLength={10} />
      {roster && roster.students.length > 0 && (
        <div className="roster pop">
          <p className="sub">📋 <b>{roster.class.name}</b>: {t('rosterHint')}</p>
          <div className="roster-grid">
            {roster.students.map((s) => (
              <button type="button" key={s.id} className="roster-kid" disabled={busy} onClick={() => pick(s)}><span>{s.avatar}</span>{s.name}</button>
            ))}
          </div>
          <p className="fine">{t('newHere')}</p>
        </div>
      )}
      {!code.trim() && <p className="fine">{t('noCode')}</p>}
      <button type="button" className="chip demo-chip" disabled={busy} onClick={demo}>👀 {t('demo')}</button>
      {demoOk && <p className="fine" role="status">✅ {code} — {t('newHere')}</p>}

      <label htmlFor="name">{t('yourName')}</label>
      <input id="name" value={name} onChange={(e) => setName(e.target.value)} placeholder={t('namePh')} maxLength={40} required />

      <label>{t('pickBuddy')} 🐾</label>
      <div className="avatars">
        {AVATARS.map((a) => (
          <button type="button" key={a} className={`avatar ${a === avatar ? 'on' : ''}`} onClick={() => setAvatar(a)} aria-label={`avatar ${a}`}>{a}</button>
        ))}
      </div>

      <label htmlFor="lang">{t('homeLang')} 🏠</label>
      <LangSelect id="lang" langs={langs} value={language} onChange={setLanguage} />
      <p className="fine">{t('homeNote')}</p>
      {!code.trim() && (
        <>
          <label htmlFor="cl">{t('schoolLang')} 📘 <span className="muted">· {t('optional')}</span></label>
          <select id="cl" value={classLang} onChange={(e) => setClassLang(e.target.value)}>
            <option value="">{t('sameHome')}</option>
            {langs.filter((l) => l.level === 'full').map((l) => <option key={l.code} value={l.code}>{l.native} · {l.name}</option>)}
          </select>
        </>
      )}

      <label className="consent">
        <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
        <span>{t('consent')}</span>
      </label>

      {error && <div className="error">{error}</div>}
      <button className="btn btn-primary big" disabled={busy || !name.trim() || !consent}>{busy ? '…' : t('go')}</button>
      <p className="fine" style={{ textAlign: 'center' }}><a href="/teacher">👩‍🏫 Teacher? Sign in here</a> · Parents: open the link your child shares from their Me page</p>
    </form>
  )
}

export default function KidApp() {
  const [kid, setKid] = useState(null)
  const [classId, setClassId] = useState(() => localStorage.getItem(CLASS_KEY))
  const [ui, setUi] = useState(() => localStorage.getItem(UI_KEY))   // the language the child picked on the first screen
  const [tab, setTab] = useState('play')
  const [langs, setLangs] = useState([])
  const [mock, setMock] = useState(false)
  const [loading, setLoading] = useState(true)
  const [offline, setOffline] = useState(false)
  const [feedback, setFeedback] = useState([])   // teacher reviews the child has not seen yet
  const [streak, setStreak] = useState(null)
  const kidId = kid?.id
  const t = useMemo(() => makeT(ui || kid?.language || 'hi'), [ui, kid?.language])
  useEffect(() => { if (kidId) api.feedback(kidId).then(setFeedback).catch(() => {}) }, [kidId, tab])
  useEffect(() => { if (kidId) api.streak(kidId).then(setStreak).catch(() => {}) }, [kidId, tab])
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

  const chooseUi = (code) => { localStorage.setItem(UI_KEY, code); setUi(code) }
  const changeUi = () => { localStorage.removeItem(UI_KEY); setUi(null) }
  const joined = (k, cid) => { localStorage.setItem(KID_KEY, k.id); setKid(k); pickClass(cid); setTab('play') }
  const leave = () => { stopSpeaking(); localStorage.removeItem(KID_KEY); localStorage.removeItem(CLASS_KEY); setKid(null); setStreak(null) }
  const nav = (tb) => { stopSpeaking(); setTab(tb) }
  const refreshProgress = () => {
    api.kid(kid.id).then(setKid).catch(() => {})
    api.streak(kid.id).then(setStreak).catch(() => {})
  }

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
      {kid && feedback.length === 0 && <FlowTip id="kid" title={t('flowTitle')} body={t('flowBody')} get={t('flowGet')} ok={t('flowOk')} />}
      <header className="kid-top">
        <Logo />
        {kid && (
          <button className="me-chip" onClick={() => nav('me')} aria-label="my profile">
            <span>{kid.avatar}</span>{kid.name} · ⭐ {kid.points?.total ?? 0}{streak?.streak > 0 ? ` · 🔥 ${streak.streak}` : ''}
          </button>
        )}
      </header>

      {offline && <div className="error wide">Can't reach the server. Start it with <code>docker compose up</code>.</div>}

      <main className="kid-main">
        {loading ? (
          <div className="center"><Chintu mood="sleepy" size={140} /><p>…</p></div>
        ) : !kid && !ui ? (
          <LanguagePick onPick={chooseUi} />
        ) : !kid ? (
          <Welcome langs={langs} ui={ui} t={t} onChangeLang={changeUi} onJoined={joined} />
        ) : tab === 'play' ? (
          <Chat kid={kid} classId={classId} onClass={pickClass} mock={mock} t={t} onGames={() => nav('games')} />
        ) : tab === 'games' ? (
          <Games kid={kid} classId={classId} streak={streak} onTalk={() => nav('play')} onPoints={refreshProgress} />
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
          {[['play', '🗣️', 'nav_talk'], ['games', '🎲', 'nav_games'], ['diary', '📖', 'nav_diary'], ['me', '🌈', 'nav_me'], ['settings', '⚙️', 'nav_settings']].map(([id, emoji, key]) => (
            <button key={id} className={tab === id ? 'on' : ''} onClick={() => nav(id)}>
              <span className="nav-emoji">{emoji}</span>{t(key)}
            </button>
          ))}
        </nav>
      )}
    </div>
  )
}

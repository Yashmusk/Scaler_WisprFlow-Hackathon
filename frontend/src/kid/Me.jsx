import { useEffect, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'
import { LangSelect } from '../fx'
import InstallCard from '../Install'
import GuruCall from './GuruCall'

const RELATIONS = [
  ['Dadi', '👵'], ['Dada', '👴'], ['Nani', '👵'], ['Nana', '👴'], ['Mummy', '👩'], ['Papa', '👨'], ['Chacha / Chachi', '🧑'], ['Other', '🧓'],
]
const emojiFor = (rel) => (RELATIONS.find(([r]) => r === rel) || [null, '🧓'])[1]

export default function Me({ kid, langs, mock, classId, onKid, onClass, onLeave }) {
  const [calling, setCalling] = useState(null)
  const [code, setCode] = useState('')
  const [msg, setMsg] = useState('')
  const [elder, setElder] = useState({ name: '', relation: 'Dadi', phone: '', language: kid.language })
  const [error, setError] = useState('')
  const [checks, setChecks] = useState([])
  useEffect(() => { api.checks(kid.id).then(setChecks).catch(() => {}) }, [kid.id])

  const sendToFamily = (c) => {
    const link = `${location.origin}/verify/${c.token}`
    const text = `${kid.name} said "${c.heard}" for ${c.textbook} in Bolona. Is that right in our boli? Please check: ${link}`
    if (navigator.share) navigator.share({ title: 'Is this word right?', text, url: link }).catch(() => {})
    else window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, '_blank', 'noopener')
  }

  const run = async (fn, ok) => {
    setError(''); setMsg('')
    try { const r = await fn(); if (r) onKid(r); if (ok) setMsg(ok) } catch (e) { setError(e.message) }
  }

  const joinAnother = async (e) => {
    e.preventDefault()
    setError(''); setMsg('')
    try {
      const r = await api.join({ name: kid.name, class_code: code, avatar: kid.avatar, language: kid.language, child_id: kid.id })
      onKid(r.kid); onClass(r.class_id); setCode(''); setMsg('Joined! New subject added 🎉')
    } catch (err) { setError(err.message) }
  }

  const addElder = (e) => {
    e.preventDefault()
    run(async () => {
      const r = await api.addElder(kid.id, elder)
      setElder({ name: '', relation: 'Dadi', phone: '', language: elder.language })
      return r
    }, 'Added to your family! 💛')
  }

  if (calling) return <GuruCall kid={kid} elder={calling} classId={classId} langs={langs} mock={mock} onEnd={() => setCalling(null)} />

  return (
    <div className="me">
      <div className="card me-card">
        <Chintu mood="happy" size={100} />
        <div>
          <h2>{kid.avatar} {kid.name}</h2>
          <label htmlFor="mylang">The language I speak at home 🏠</label>
          <LangSelect id="mylang" langs={langs} value={kid.language} onChange={(language) => run(() => api.updateKid(kid.id, { language }))} />
        </div>
      </div>

      <div className="card">
        <h3>📚 मेरी क्लास</h3>
        {kid.classes.map((c) => (
          <button key={c.id} className={`class-row ${c.id === classId ? 'on' : ''}`} onClick={() => onClass(c.id)}>
            <b>{c.name}</b><span>{c.subject.toUpperCase()} · {c.teacher} · 📘 {(langs.find((l) => l.code === c.language) || {}).name}</span>
          </button>
        ))}
        {kid.classes.length === 0 && (
          <>
            <label htmlFor="cl">Language taught at my school 📘</label>
            <select id="cl" value={kid.class_language} onChange={(e) => run(() => api.updateKid(kid.id, { class_language: e.target.value }))}>
              {langs.filter((l) => l.level === 'full').map((l) => <option key={l.code} value={l.code}>{l.native} · {l.name}</option>)}
            </select>
          </>
        )}
        <form className="inline" onSubmit={joinAnother}>
          <input value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="Another class code" maxLength={10} />
          <button className="btn btn-teal" disabled={!code.trim()}>Join</button>
        </form>
      </div>

      <div className="card">
        <h3>👨‍👩‍👧 मेरा परिवार: मम्मी-पापा, दादा-दादी</h3>
        <p className="sub">Chintu can phone them, ask what they call things at home, and learn their words. They show up in your diary!</p>
        {kid.elders.length === 0 && <p className="muted">No one added yet.</p>}
        {kid.elders.map((e) => (
          <div key={e.id} className="elder">
            <span className="elder-emoji">{emojiFor(e.relation)}</span>
            <div className="elder-info"><b>{e.name}</b><span>{e.relation}{e.phone ? ` · ${e.phone}` : ''}</span></div>
            <button className="btn btn-green small" onClick={() => setCalling(e)}>📞 फ़ोन करो</button>
            <button className="icon-btn" aria-label={`remove ${e.name}`} onClick={() => run(() => api.removeElder(kid.id, e.id))}>✕</button>
          </div>
        ))}
        <form className="elder-form" onSubmit={addElder}>
          <input value={elder.name} onChange={(e) => setElder({ ...elder, name: e.target.value })} placeholder="Name (e.g. Kamla Devi)" maxLength={40} required />
          <select value={elder.relation} onChange={(e) => setElder({ ...elder, relation: e.target.value })}>
            {RELATIONS.map(([r, em]) => <option key={r} value={r}>{em} {r}</option>)}
          </select>
          <input value={elder.phone} onChange={(e) => setElder({ ...elder, phone: e.target.value })} placeholder="Phone (optional)" inputMode="tel" maxLength={20} />
          <LangSelect langs={langs} value={elder.language} onChange={(language) => setElder({ ...elder, language })} />
          <button className="btn btn-pink" disabled={!elder.name.trim()}>＋ परिवार में जोड़ो</button>
        </form>
        <p className="fine">Calls are a demo: Chintu rings inside this app. A real phone call (for basic keypad phones) needs a telephony provider and is on the roadmap.</p>
      </div>

      <div className="card">
        <h3>👪 पैरेंट लिंक</h3>
        <p className="sub">Send this private link to Mummy or Papa. They get safety alerts and can set daily chat limits.</p>
        <div className="inline">
          <button className="btn btn-teal" onClick={() => navigator.clipboard?.writeText(`${location.origin}/parent/${kid.guardian_token}`).then(() => setMsg('Parent link copied! 📋'))}>📋 Copy link</button>
          <button className="btn btn-green" onClick={() => { const u = `${location.origin}/parent/${kid.guardian_token}`; const t = `Bolona parent page for ${kid.name}: ${u}`; if (navigator.share) navigator.share({ text: t }).catch(() => {}); else window.open(`https://wa.me/?text=${encodeURIComponent(t)}`, '_blank', 'noopener') }}>📤 Share</button>
        </div>
      </div>

      <InstallCard what="Bolona" />

      {checks.length > 0 && (
        <div className="card">
          <h3>🔍 परिवार से पूछने वाले शब्द</h3>
          <p className="sub">Chintu didn't know these words. Ask Mummy, Papa or Dadi: is it right in your boli? Your teacher sees the answer too.</p>
          {checks.map((c) => {
            const yes = c.votes.filter((v) => v.verdict === 'correct').length
            const no = c.votes.filter((v) => v.verdict === 'incorrect').length
            return (
              <div key={c.token} className="elder">
                <span className="elder-emoji">{c.emoji}</span>
                <div className="elder-info">
                  <b>“{c.heard}”</b>
                  <span>for {c.textbook}{c.status === 'approved' ? ' · ✅ teacher approved' : ''}</span>
                  {c.votes.length > 0 && <span>{yes > 0 && `👍 ${yes} said right `}{no > 0 && `👎 ${no} said no `}{c.votes.filter((v) => v.suggestion).map((v) => `· ${v.voter}: ${v.suggestion}`).join(' ')}</span>}
                </div>
                <button className="btn btn-green small" onClick={() => sendToFamily(c)}>📤 परिवार से पूछो</button>
              </div>
            )
          })}
        </div>
      )}

      <p className="fine">🧠 See everything Chintu remembers about you in the <b>Settings</b> tab.</p>
      {msg && <div className="ok-msg">{msg}</div>}
      {error && <div className="error">{error}</div>}
      <button className="btn btn-ghost" onClick={onLeave}>↩ {kid.name} नहीं हो? दूसरा खिलाड़ी</button>
    </div>
  )
}

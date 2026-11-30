import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import Chintu from './Chintu'
import { Bubbles, Logo } from './fx'

const CATS = { self_harm: '🚨 Worrying words (self-harm)', abuse_risk: '🚨 May be unsafe at home or outside', inappropriate: 'Unkind or inappropriate words' }

// Parent / guardian page, opened from a private link. Alerts, controls, and what Chintu remembers.
export default function Guardian() {
  const token = location.pathname.split('/').filter(Boolean)[1]
  const [d, setD] = useState(null)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)
  const [weekly, setWeekly] = useState(null)
  useEffect(() => { api.weekly(token).then(setWeekly).catch(() => {}) }, [token])
  const load = useCallback(() => api.guardian(token).then(setD).catch((e) => setError(e.message)), [token])
  useEffect(() => { load() }, [load])

  async function save(patch) {
    const next = { ...d.settings, ...patch }
    setD({ ...d, settings: next })
    await api.guardianSettings(token, next)
    setSaved(true); setTimeout(() => setSaved(false), 1500)
  }
  async function seen(id) { await api.guardianSeen(token, id); load() }
  async function forget() { if (confirm('Delete everything Chintu remembers about this child?')) { await api.guardianForget(token); load() } }

  const serious = d?.alerts.filter((a) => a.category !== 'inappropriate' && a.status === 'new') || []

  return (
    <div className="kid-shell">
      <Bubbles />
      <header className="kid-top"><div className="t-brand"><Logo /><span className="t-tag">for parents</span></div></header>
      <main className="kid-main wide guardian">
        {error ? <div className="card error">{error}</div> : !d ? <div className="center"><Chintu mood="sleepy" size={120} /></div> : (
          <>
            <div className="card me-card"><Chintu mood="happy" size={90} /><div><h2>{d.child.avatar} {d.child.name}</h2><p className="sub">Parent view · अभिभावक पेज · {d.child.sessions} visits{d.child.consent_at ? ` · consent given ${d.child.consent_at.slice(0, 10)}` : ''}</p></div></div>

            {serious.length > 0 && (
              <div className="card danger-card">
                <h3>⚠️ Please check on {d.child.name}</h3>
                {serious.map((a) => (
                  <div key={a.id} className="alert-row">
                    <b>{CATS[a.category]}</b><div className="quote">“{a.quote}”</div>
                    <small>{a.created_at} UTC</small>
                    <div className="helplines"><a className="btn btn-red small" href="tel:1098">📞 Childline 1098</a><a className="btn btn-red small" href="tel:14416">📞 Tele-MANAS 14416</a><button className="btn btn-ghost small" onClick={() => seen(a.id)}>✓ I've seen this</button></div>
                  </div>
                ))}
                <p className="fine">Talk to your child gently and without blame. Bolona only noticed these words; it cannot know how your child feels.</p>
              </div>
            )}

            {weekly && (
              <div className="card weekly-card">
                <h3>📊 इस हफ़्ते की रिपोर्ट · Weekly report</h3>
                <pre className="weekly">{weekly.text_hi}</pre>
                <div className="helplines">
                  <button className="btn btn-green small" onClick={() => { const t = weekly.text_hi; if (navigator.share) navigator.share({ text: t }).catch(() => {}); else window.open(`https://wa.me/?text=${encodeURIComponent(t)}`, '_blank', 'noopener') }}>📤 WhatsApp पर भेजो</button>
                  <button className="btn btn-ghost small" onClick={() => navigator.clipboard?.writeText(weekly.text_en)}>📋 Copy in English</button>
                </div>
              </div>
            )}

            <div className="card">
              <h3>🎛 Controls</h3>
              <label className="switch"><input type="checkbox" checked={d.settings.chat_enabled} onChange={(e) => save({ chat_enabled: e.target.checked })} /> Allow chatting with Chintu</label>
              <label htmlFor="lim">Daily chat limit (messages per day)</label>
              <select id="lim" value={d.settings.daily_limit} onChange={(e) => save({ daily_limit: Number(e.target.value) })}>
                {[10, 20, 40, 80, 0].map((n) => <option key={n} value={n}>{n === 0 ? 'No limit' : `${n} messages`}</option>)}
              </select>
              <p className="sub">Today: {d.usage_today} messages used.{saved && ' ✓ Saved'}</p>
            </div>

            <div className="card">
              <h3>🛡 Safety log</h3>
              {d.alerts.length === 0 ? <p className="muted">Nothing to report. 💚</p> : d.alerts.map((a) => (
                <div key={a.id} className="log-row"><span className={a.category === 'inappropriate' ? '' : 'pill warn'}>{CATS[a.category]}</span> <span className="muted">“{a.quote}” · {a.created_at}</span></div>
              ))}
              <p className="fine">Chintu never discusses violence, adult topics or anything scary, never asks for private details, and tells a grown-up when a child says something worrying.</p>
            </div>

            <div className="card">
              <h3>🧠 What Chintu knows</h3>
              <p>{d.summary || <span className="muted">A short summary appears after a few chats.</span>}</p>
              {d.topics.length > 0 && <p><b>Recent topics:</b> {d.topics.join(' · ')}</p>}
              {d.learned.length > 0 && <p><b>Words known:</b> {d.learned.map((w) => <span key={w} className="pill">{w}</span>)}</p>}
              {d.home_words.length > 0 && <p><b>Home words taught:</b> {d.home_words.map((w) => <span key={w} className="pill">{w}</span>)}</p>}
              <button className="btn btn-ghost" onClick={forget}>🧹 Delete Chintu's memory</button>
            </div>
          </>
        )}
      </main>
    </div>
  )
}

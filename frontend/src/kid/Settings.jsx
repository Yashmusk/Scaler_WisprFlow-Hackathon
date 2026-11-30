import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'

const Group = ({ title, items, empty }) => (
  <div className="mem-group">
    <h4>{title}</h4>
    {items.length === 0 ? <span className="muted">{empty}</span> : items.map((t, i) => <span key={i} className="pill">{t}</span>)}
  </div>
)

// Settings: everything Chintu has saved about this child, plus how to clear it.
export default function Settings({ kid, onLeave }) {
  const [m, setM] = useState(null)
  const [error, setError] = useState('')
  const [confirm, setConfirm] = useState(null)   // 'memory' | 'all'
  const [copied, setCopied] = useState(0)
  async function copyWords() {
    const { words } = await api.dictionary(kid.id)
    await navigator.clipboard.writeText(words.join('\n'))
    setCopied(words.length); setTimeout(() => setCopied(0), 2500)
  }
  const load = useCallback(() => api.memory(kid.id).then(setM).catch((e) => setError(e.message)), [kid.id])
  useEffect(() => { load() }, [load])

  async function wipe(kind) {
    setError('')
    try {
      if (kind === 'memory') { await api.clearMemory(kid.id); setConfirm(null); load() }
      else { await api.deleteKid(kid.id); onLeave() }
    } catch (e) { setError(e.message) }
  }

  if (error && !m) return <div className="card error">{error}</div>
  if (!m) return <div className="center"><Chintu mood="sleepy" size={120} /></div>
  const c = m.counts

  return (
    <div className="settings">
      <div className="diary-head">
        <Chintu mood="happy" size={100} />
        <div>
          <h2>Chintu's memory 🧠</h2>
          <p className="sub">Everything Chintu has saved about {m.name}, so every chat continues from where you stopped.</p>
        </div>
      </div>

      <div className="kpis">
        <div className="kpi k1"><b>{m.sessions}</b><span>visits</span></div>
        <div className="kpi k2"><b>{c.mastered}</b><span>words mastered</span></div>
        <div className="kpi k3"><b>{c.memories}</b><span>memories saved</span></div>
      </div>

      <div className="card">
        <h3>📝 Summary</h3>
        <p>{m.summary || <span className="muted">Chintu writes a short summary after a few chats (needs a free Gemini or Groq key).</span>}</p>
        <Group title="⭐ Words you know" items={m.learned} empty="None yet" />
        <Group title="🏠 Home words you taught Chintu" items={m.home_words} empty="None yet" />
        <Group title="💪 Still practising" items={m.struggles} empty="Nothing, great!" />
        <Group title="🌈 Things Chintu knows about you" items={m.facts} empty="Chintu picks these up while you chat" />
        <Group title="👵 Words from family" items={m.elder_words.map((e) => `${e.word} — ${e.who}`)} empty="Call a family member from the Me tab" />
      </div>

      <div className="card">
        <h3>💬 Saved chat (last {m.messages.length})</h3>
        <div className="chat saved-chat">
          {m.messages.length === 0 && <span className="muted">No chat saved yet.</span>}
          {m.messages.map((x, i) => (
            <div key={i} className={`bubble ${x.role === 'chintu' ? 'chintu' : 'child'}`}>{x.text}</div>
          ))}
        </div>
      </div>

      <div className="card wispr-card">
        <h3>🎙 Talk with Wispr Flow</h3>
        <p className="sub">Wispr Flow turns your voice into text in <b>any app</b>, in 100+ languages, even when you mix Hindi and English. Use it in Bolona's text box:</p>
        <ol className="steps">
          <li>Install Wispr Flow on this device (phone keyboard or laptop app).</li>
          <li>Tap the <b>text box</b> on the Talk tab, press your Flow key (Alt on laptop), and speak.</li>
          <li>Flow types what you said. Press Enter and Chintu answers!</li>
        </ol>
        <p className="sub"><b>Tip:</b> add our words to Flow's <b>Dictionary</b> so it spells home words like छाता correctly.</p>
        <button className="btn btn-primary" onClick={copyWords}>{copied ? `✓ Copied ${copied} words` : '📋 Copy words for Flow Dictionary'}</button>
      </div>

      <div className="card">
        <h3>💾 Where is it stored?</h3>
        <p className="sub">On this app's server, in its database, linked to your child profile: {c.messages} chat lines, {c.memories} memories and {c.answers} answers. Your teacher sees only progress, not your chat.</p>
        {confirm ? (
          <div className="confirm-box">
            <b>{confirm === 'memory' ? 'Forget everything Chintu remembers?' : `Delete ${m.name} and all saved data?`}</b>
            <div className="inline">
              <button className="btn btn-red" onClick={() => wipe(confirm)}>Yes, delete</button>
              <button className="btn btn-ghost" onClick={() => setConfirm(null)}>Cancel</button>
            </div>
          </div>
        ) : (
          <div className="inline">
            <button className="btn btn-ghost" onClick={() => setConfirm('memory')}>🧹 Clear Chintu's memory</button>
            <button className="btn btn-ghost" onClick={() => setConfirm('all')}>🗑 Delete my data</button>
          </div>
        )}
        {error && <div className="error">{error}</div>}
      </div>
    </div>
  )
}

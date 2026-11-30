import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'
import { LANG_TILES } from '../i18n'
import { getVoiceStyle, setVoiceStyle, speak } from '../speech'

const VOICES = [['cub', '🐯 Chintu (kid voice)'], ['calm', '🙂 Calm voice'], ['man', '👨 Deeper voice'], ['device', '📱 My phone voice']]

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
  const [voice, setVoice] = useState(getVoiceStyle())
  const pickVoiceStyle = (v) => { setVoiceStyle(v); setVoice(v); speak('नमस्ते दोस्त! मैं चिंटू हूँ।', (LANG_TILES.find((l) => l.code === kid.language) || {}).tts || 'hi-IN') }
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
          <h2>चिंटू की याद 🧠</h2>
          <p className="sub">Everything Chintu has saved about {m.name}, so every chat continues from where you stopped.</p>
        </div>
      </div>

      <div className="kpis">
        <div className="kpi k1"><b>{m.sessions}</b><span>visits</span></div>
        <div className="kpi k2"><b>{c.mastered}</b><span>words mastered</span></div>
        <div className="kpi k3"><b>{c.memories}</b><span>memories saved</span></div>
      </div>

      <div className="card">
        <h3>📝 सारांश</h3>
        <p>{m.summary || <span className="muted">Chintu writes a short summary after a few chats (needs a free Gemini or Groq key).</span>}</p>
        <Group title="⭐ जो शब्द तुम जानते हो" items={m.learned} empty="None yet" />
        <Group title="🏠 घर के शब्द जो तुमने सिखाए" items={m.home_words} empty="None yet" />
        <Group title="💪 अभी अभ्यास चाहिए" items={m.struggles} empty="Nothing, great!" />
        <Group title="🌈 Things Chintu knows about you" items={m.facts} empty="Chintu picks these up while you chat" />
        <Group title="👵 परिवार से मिले शब्द" items={m.elder_words.map((e) => `${e.word} — ${e.who}`)} empty="Call a family member from the Me tab" />
      </div>

      <div className="card">
        <h3>💬 पुरानी बातें (last {m.messages.length})</h3>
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
        <h3>🔊 Chintu's voice</h3>
        <p className="sub">Tap one to hear it.</p>
        {VOICES.map(([k, label]) => (
          <button key={k} className={`btn ${voice === k ? 'btn-primary' : 'btn-ghost'}`} style={{ margin: 4 }} onClick={() => pickVoiceStyle(k)}>{label}</button>
        ))}
      </div>

      <div className="card">
        <h3>💾 ये कहाँ रखा है?</h3>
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
            <button className="btn btn-ghost" onClick={() => setConfirm('memory')}>🧹 चिंटू की याद मिटाओ</button>
            <button className="btn btn-ghost" onClick={() => setConfirm('all')}>🗑 मेरा डेटा हटाओ</button>
          </div>
        )}
        {error && <div className="error">{error}</div>}
      </div>
    </div>
  )
}

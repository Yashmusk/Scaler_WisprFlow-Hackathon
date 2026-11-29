import { useEffect, useState } from 'react'
import { api } from './api'
import Chintu from './Chintu'
import { Bubbles, Logo } from './fx'

// Public page a parent / grandparent opens from a shared link: "is this child saying the word correctly in your boli?"
export default function Verify() {
  const token = location.pathname.split('/').filter(Boolean)[1]
  const [info, setInfo] = useState(null)
  const [voter, setVoter] = useState('')
  const [suggestion, setSuggestion] = useState('')
  const [sent, setSent] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => { api.verify(token).then(setInfo).catch((e) => setError(e.message)) }, [token])

  async function answer(verdict) {
    setError('')
    try {
      await api.vote(token, { voter, verdict, suggestion })
      setSent(verdict)
    } catch (e) { setError(e.message) }
  }

  return (
    <div className="kid-shell">
      <Bubbles />
      <header className="kid-top"><Logo /></header>
      <main className="kid-main">
        <div className="card pop welcome">
          {error && !info ? <div className="error">{error}</div> : !info ? <p>Loading…</p> : sent ? (
            <>
              <Chintu mood="wow" size={150} />
              <h2>Thank you! 🙏</h2>
              <p className="sub">{sent === 'correct' ? `Chintu will remember ${info.heard} as a real word.` : "We'll tell the teacher. Thank you for helping."}</p>
            </>
          ) : (
            <>
              <Chintu mood="confused" size={130} />
              <h2>Please help Chintu 🐯</h2>
              <p><b>{info.child}</b> was asked about <span className="emo">{info.emoji}</span> <b>{info.textbook}</b> ({info.meaning}) and said:</p>
              <div className="verify-word">“{info.heard}”</div>
              <p className="sub">In your boli / language, is that a correct word for this?<br />आपकी बोली में क्या ये सही शब्द है?</p>
              <div className="verify-btns">
                <button className="btn btn-green big" onClick={() => answer('correct')}>✅ Yes, it's right · हाँ, सही है</button>
                <button className="btn btn-red big" onClick={() => answer('incorrect')}>❌ No · नहीं</button>
              </div>
              <label htmlFor="sug">What do you call it? <span className="muted">(optional)</span></label>
              <input id="sug" value={suggestion} onChange={(e) => setSuggestion(e.target.value)} placeholder="Your word · आपका शब्द" maxLength={40} />
              <label htmlFor="vn">Your name <span className="muted">(optional)</span></label>
              <input id="vn" value={voter} onChange={(e) => setVoter(e.target.value)} placeholder="e.g. Dadi" maxLength={40} />
              {error && <div className="error">{error}</div>}
              <p className="fine">The teacher also sees your answer. No sign-up needed.</p>
            </>
          )}
        </div>
      </main>
    </div>
  )
}

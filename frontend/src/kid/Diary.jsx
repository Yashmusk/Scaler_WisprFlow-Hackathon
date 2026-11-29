import { useEffect, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'

const COLORS = ['#ffe3ef', '#e0f7f3', '#fff3c4', '#ece4ff', '#ffe8d1']

// Chintu's diary: a sticker for every word the child (or a grandparent) taught him.
export default function Diary({ kid }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { api.diary(kid.id).then(setData).catch((e) => setError(e.message)) }, [kid.id])

  if (error) return <div className="card error">{error}</div>
  if (!data) return <div className="center"><Chintu mood="sleepy" size={120} /></div>

  return (
    <div className="diary">
      <div className="diary-head">
        <Chintu mood="happy" size={110} />
        <div>
          <h2>Chintu's Diary 📖</h2>
          <p className="sub">Every word you teach me gets a sticker!</p>
        </div>
      </div>

      {data.facts.length > 0 && (
        <div className="card soft">
          <h3>🧠 Things Chintu remembers about you</h3>
          <p>{data.facts.map((f) => <span key={f} className="pill">{f}</span>)}</p>
        </div>
      )}

      {data.stamps.length === 0 ? (
        <div className="card center">Nothing here yet. Play a game and teach Chintu a word! 🌟</div>
      ) : (
        <div className="stamps">
          {data.stamps.map((s, i) => (
            <div key={i} className="stamp pop" style={{ background: COLORS[i % COLORS.length], animationDelay: `${i * 0.04}s`, '--tilt': `${((i * 7) % 9) - 4}deg` }}>
              <div className="stamp-kind">{s.kind === 'elder' ? '👵 family word' : s.kind === 'home' ? '🏠 home word' : '⭐ learned'}</div>
              <div className="stamp-word">{s.word}</div>
              {s.textbook && <div className="stamp-sub">= {s.textbook} 📘</div>}
              {s.who && <div className="stamp-sub">taught by {s.who}</div>}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

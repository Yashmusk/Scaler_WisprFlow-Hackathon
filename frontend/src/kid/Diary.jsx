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
          <h2>चिंटू की डायरी 📖</h2>
          <p className="sub">तुम जो भी शब्द सिखाओगे, उस पर एक स्टिकर लगेगा!</p>
        </div>
      </div>

      {data.facts.length > 0 && (
        <div className="card soft">
          <h3>🧠 चिंटू को तुम्हारे बारे में याद है</h3>
          <p>{data.facts.map((f) => <span key={f} className="pill">{f}</span>)}</p>
        </div>
      )}

      {data.stamps.length === 0 ? (
        <div className="card center">अभी कुछ नहीं है। चिंटू को कोई शब्द सिखाओ! 🌟</div>
      ) : (
        <div className="stamps">
          {data.stamps.map((s, i) => (
            <div key={i} className="stamp pop" style={{ background: COLORS[i % COLORS.length], animationDelay: `${i * 0.04}s`, '--tilt': `${((i * 7) % 9) - 4}deg` }}>
              <div className="stamp-kind">{s.kind === 'elder' ? '👵 परिवार का शब्द' : s.kind === 'home' ? '🏠 घर का शब्द' : '⭐ सीखा'}</div>
              <div className="stamp-word">{s.word}</div>
              {s.textbook && <div className="stamp-sub">= {s.textbook} 📘</div>}
              {s.who && <div className="stamp-sub">{s.who} ने सिखाया</div>}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

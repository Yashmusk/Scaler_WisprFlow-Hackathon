import { useCallback, useEffect, useState } from 'react'
import { api } from './api'

const DIALECTS = ['bhojpuri', 'maithili', 'marwari', 'other']

function Buckets({ b }) {
  const total = b.knows_both + b.concept_not_word + b.not_yet
  if (!total) return <span className="muted">No answers yet</span>
  const seg = (n, cls, label) =>
    n > 0 && <span className={`seg ${cls}`} style={{ flex: n }} title={`${label}: ${n}`}>{n}</span>
  return (
    <div className="bar">
      {seg(b.knows_both, 'ok', 'Knows concept + word')}
      {seg(b.concept_not_word, 'word', 'Knows concept, missing word')}
      {seg(b.not_yet, 'concept', 'Not yet')}
    </div>
  )
}

function NewWord({ w, onDone }) {
  const [dialect, setDialect] = useState('bhojpuri')
  const act = async (approve) => { await api.reviewWord(w.id, approve, dialect); onDone() }
  return (
    <li className="newword">
      <span className="heard">“{w.heard}”</span>
      <span className="muted">for</span> <b>{w.textbook}</b>
      <select value={dialect} onChange={(e) => setDialect(e.target.value)}>
        {DIALECTS.map((d) => <option key={d}>{d}</option>)}
      </select>
      <button className="small ok" onClick={() => act(true)}>✓ Add</button>
      <button className="small" onClick={() => act(false)}>✕</button>
    </li>
  )
}

export default function Teacher() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const load = useCallback(() => api.dashboard().then(setData).catch((e) => setError(e.message)), [])
  useEffect(() => { load() }, [load])

  if (error) return <div className="card error">{error}</div>
  if (!data) return <div className="card">Loading…</div>

  const top = data.items.filter((i) => i.pre_teach_score > 0).slice(0, 3)

  return (
    <div className="teacher">
      <div className="t-head">
        <h2>Class dashboard</h2>
        <button className="small" onClick={load}>↻ Refresh</button>
      </div>

      <div className="kpis">
        <div className="kpi"><b>{data.children}</b><span>children played</span></div>
        <div className="kpi"><b>{data.items.reduce((n, i) => n + i.mastered, 0)}</b><span>words mastered</span></div>
        <div className="kpi"><b>{data.new_words.length}</b><span>new home words to review</span></div>
      </div>

      {top.length > 0 && (
        <div className="card pre">
          <h3>📌 Pre-teach before this chapter</h3>
          <p>
            {top.map((i) => (
              <span key={i.id} className="pill">{i.emoji} {i.textbook}
                {Object.keys(i.dialect_words)[0] && <em> — kids say {Object.keys(i.dialect_words)[0].split(' (')[0]}</em>}
              </span>
            ))}
          </p>
        </div>
      )}

      <div className="legend">
        <span><i className="seg ok" /> Knows concept + word</span>
        <span><i className="seg word" /> Knows concept, missing word → vocabulary</span>
        <span><i className="seg concept" /> Not yet → teach the concept</span>
      </div>

      <table className="words">
        <thead>
          <tr><th>Word</th><th>Children</th><th>Home words used</th><th>Mastered</th><th>Stumbled</th></tr>
        </thead>
        <tbody>
          {data.items.map((i) => (
            <tr key={i.id}>
              <td><span className="emo">{i.emoji}</span> <b>{i.textbook}</b> <span className="muted">{i.meaning}</span></td>
              <td><Buckets b={i.buckets} /></td>
              <td>
                {Object.entries(i.dialect_words).map(([w, n]) => <span key={w} className="pill">{w} ×{n}</span>)}
              </td>
              <td>{i.mastered}</td>
              <td>{i.stumbled}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="card">
        <h3>🆕 New home words heard</h3>
        <p className="muted">Words Chintu didn't know. Add them so they're recognised next time — and celebrated.</p>
        {data.new_words.length === 0 ? <p className="muted">None yet.</p> : (
          <ul className="newwords">{data.new_words.map((w) => <NewWord key={w.id} w={w} onDone={load} />)}</ul>
        )}
      </div>
    </div>
  )
}

import { useMemo, useRef, useState } from 'react'

export const shuffle = (a) => {
  const b = [...a]
  for (let i = b.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [b[i], b[j]] = [b[j], b[i]]
  }
  return b
}
export const sample = (a, n) => shuffle(a).slice(0, n)

export function GameFrame({ title, emoji, round, total, onQuit, children }) {
  return (
    <div className="game">
      <div className="game-top">
        <button className="chip" onClick={onQuit}>← Games</button>
        <b>{emoji} {title}</b>
        <span className="pill">{Math.min(round, total)}/{total}</span>
      </div>
      <div className="gbar"><span style={{ width: `${(Math.min(round, total) - 1) / total * 100}%` }} /></div>
      {children}
    </div>
  )
}

// Drag a chip onto its target (pointer events, so it works with a finger as well as a mouse).
// pairs: [{ id, chip: 'छाता', target: { emoji, label } }]
export function DragMatch({ pairs, onDone, hint }) {
  const chips = useMemo(() => shuffle(pairs), [pairs])
  const [placed, setPlaced] = useState({})
  const [mistakes, setMistakes] = useState({})
  const [drag, setDrag] = useState(null)
  const [wrong, setWrong] = useState(null)
  const start = useRef(null)

  const down = (e, id) => {
    if (placed[id]) return
    e.currentTarget.setPointerCapture(e.pointerId)
    start.current = { x: e.clientX, y: e.clientY }
    setDrag({ id, dx: 0, dy: 0 })
  }
  const move = (e) => drag && setDrag({ ...drag, dx: e.clientX - start.current.x, dy: e.clientY - start.current.y })
  const up = (e) => {
    if (!drag) return
    const target = document.elementsFromPoint(e.clientX, e.clientY).find((el) => el.dataset?.drop)
    const id = drag.id
    setDrag(null)
    if (!target) return
    if (target.dataset.drop === id) {
      const next = { ...placed, [id]: true }
      setPlaced(next)
      if (Object.keys(next).length === pairs.length) {
        setTimeout(() => onDone(pairs.map((p) => ({ item_id: p.id, correct: !mistakes[p.id] }))), 700)
      }
    } else {
      setMistakes((m) => ({ ...m, [id]: (m[id] || 0) + 1 }))
      setWrong(target.dataset.drop)
      setTimeout(() => setWrong(null), 500)
    }
  }

  return (
    <div className="dm">
      {hint && <p className="hint">{hint}</p>}
      <div className="dm-targets">
        {pairs.map((p) => (
          <div key={p.id} data-drop={p.id} className={`dm-target ${placed[p.id] ? 'ok' : ''} ${wrong === p.id ? 'bad' : ''}`}>
            <span className="dm-emoji">{p.target.emoji}</span>
            {p.target.label && <b>{p.target.label}</b>}
            <span className="dm-slot">{placed[p.id] ? `✓ ${p.chip}` : '…'}</span>
          </div>
        ))}
      </div>
      <div className="dm-chips">
        {chips.map((p) => (
          <div
            key={p.id}
            className={`dm-chip ${placed[p.id] ? 'gone' : ''} ${drag?.id === p.id ? 'lift' : ''}`}
            style={drag?.id === p.id ? { transform: `translate(${drag.dx}px, ${drag.dy}px) rotate(-4deg) scale(1.1)` } : undefined}
            onPointerDown={(e) => down(e, p.id)} onPointerMove={move} onPointerUp={up} onPointerCancel={() => setDrag(null)}
          >{p.chip}</div>
        ))}
      </div>
    </div>
  )
}

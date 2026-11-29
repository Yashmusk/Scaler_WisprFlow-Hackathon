import { useEffect, useMemo, useRef, useState } from 'react'
import { speak } from '../speech'
import { DragMatch, GameFrame, sample, shuffle } from './shared'

// Every game gets { items, tts, onDone(results), onQuit } and finishes with [{ item_id, correct }].
// "correct" means right on the first try, so guessing doesn't earn points.

const ROUNDS = 6

function useRounds(items, n = ROUNDS) {
  return useMemo(() => sample(items, Math.min(n, items.length)), [items, n])
}

// 1. Picture Quiz: which word goes with the picture?
export function PictureQuiz({ items, onDone, onQuit }) {
  const rounds = useRounds(items)
  const [i, setI] = useState(0)
  const [res, setRes] = useState([])
  const [wrong, setWrong] = useState([])
  const [good, setGood] = useState(null)
  const cur = rounds[i]
  const options = useMemo(() => shuffle([cur, ...sample(items.filter((x) => x.id !== cur.id), 3)]), [cur, items])

  function pick(o) {
    if (good) return
    if (o.id !== cur.id) { setWrong((w) => [...w, o.id]); return }
    setGood(o.id)
    const next = [...res, { item_id: cur.id, correct: wrong.length === 0 }]
    setTimeout(() => {
      setGood(null); setWrong([])
      if (i + 1 >= rounds.length) onDone(next); else { setRes(next); setI(i + 1) }
    }, 800)
  }
  return (
    <GameFrame title="Picture Quiz" emoji="🖼️" round={i + 1} total={rounds.length} onQuit={onQuit}>
      <div className="big-emoji pop" key={cur.id}>{cur.emoji}</div>
      <p className="hint">Which word is this?</p>
      <div className="opts">
        {options.map((o) => (
          <button key={o.id} className={`opt ${good === o.id ? 'good' : ''} ${wrong.includes(o.id) ? 'bad' : ''}`} onClick={() => pick(o)}>{o.textbook}</button>
        ))}
      </div>
    </GameFrame>
  )
}

// 2. Listen & Pick: Chintu says a word, tap the right picture.
export function ListenPick({ items, tts, onDone, onQuit }) {
  const rounds = useRounds(items)
  const [i, setI] = useState(0)
  const [res, setRes] = useState([])
  const [wrong, setWrong] = useState([])
  const [good, setGood] = useState(null)
  const cur = rounds[i]
  const options = useMemo(() => shuffle([cur, ...sample(items.filter((x) => x.id !== cur.id), 3)]), [cur, items])
  useEffect(() => { speak(cur.textbook, tts) }, [cur, tts])

  function pick(o) {
    if (good) return
    if (o.id !== cur.id) { setWrong((w) => [...w, o.id]); return }
    setGood(o.id)
    const next = [...res, { item_id: cur.id, correct: wrong.length === 0 }]
    setTimeout(() => {
      setGood(null); setWrong([])
      if (i + 1 >= rounds.length) onDone(next); else { setRes(next); setI(i + 1) }
    }, 800)
  }
  return (
    <GameFrame title="Listen & Pick" emoji="🔊" round={i + 1} total={rounds.length} onQuit={onQuit}>
      <button className="big-speaker" onClick={() => speak(cur.textbook, tts)} aria-label="hear again">🔊</button>
      <p className="hint">Tap to hear Chintu again. Which picture is it?</p>
      <div className="opts pics">
        {options.map((o) => (
          <button key={o.id} className={`opt pic ${good === o.id ? 'good' : ''} ${wrong.includes(o.id) ? 'bad' : ''}`} onClick={() => pick(o)}>{o.emoji}</button>
        ))}
      </div>
    </GameFrame>
  )
}

// 3. Memory Flip: match each picture with its word.
export function MemoryFlip({ items, onDone, onQuit }) {
  const chosen = useMemo(() => sample(items, Math.min(6, items.length)), [items])
  const cards = useMemo(
    () => shuffle(chosen.flatMap((it) => [{ key: `${it.id}-p`, id: it.id, face: it.emoji }, { key: `${it.id}-w`, id: it.id, face: it.textbook }])),
    [chosen],
  )
  const [open, setOpen] = useState([])
  const [done, setDone] = useState({})
  const [missed, setMissed] = useState({})
  const [moves, setMoves] = useState(0)

  function flip(c) {
    if (open.length === 2 || open.includes(c.key) || done[c.id]) return
    const now = [...open, c.key]
    setOpen(now)
    if (now.length < 2) return
    setMoves((m) => m + 1)
    const [a, b] = now.map((k) => cards.find((x) => x.key === k))
    if (a.id === b.id) {
      const nd = { ...done, [a.id]: true }
      setTimeout(() => {
        setDone(nd); setOpen([])
        if (Object.keys(nd).length === chosen.length) setTimeout(() => onDone(chosen.map((it) => ({ item_id: it.id, correct: !missed[it.id] }))), 500)
      }, 500)
    } else {
      setMissed((m) => ({ ...m, [a.id]: true, [b.id]: true }))
      setTimeout(() => setOpen([]), 900)
    }
  }
  return (
    <GameFrame title="Memory Flip" emoji="🃏" round={Object.keys(done).length + 1} total={chosen.length} onQuit={onQuit}>
      <p className="hint">Flip two cards. Match each picture with its word! · Moves: {moves}</p>
      <div className="cards">
        {cards.map((c) => {
          const up = open.includes(c.key) || done[c.id]
          return (
            <button key={c.key} className={`mcard ${up ? 'up' : ''} ${done[c.id] ? 'done' : ''}`} onClick={() => flip(c)}>
              <span className="mface back">❓</span><span className="mface front">{c.face}</span>
            </button>
          )
        })}
      </div>
    </GameFrame>
  )
}

// 4. Complete the Word: fill the missing letter (works for any script: it splits into letters-with-matras).
const graphemes = (w) => [...new Intl.Segmenter(undefined, { granularity: 'grapheme' }).segment(w)].map((s) => s.segment)

export function CompleteWord({ items, onDone, onQuit }) {
  const usable = useMemo(() => items.filter((x) => graphemes(x.textbook).length >= 2), [items])
  const rounds = useRounds(usable, 5)
  const [i, setI] = useState(0)
  const [res, setRes] = useState([])
  const [wrong, setWrong] = useState([])
  const [filled, setFilled] = useState(false)
  const cur = rounds[i]
  const round = useMemo(() => {
    const parts = graphemes(cur.textbook)
    const idx = Math.floor(Math.random() * parts.length)
    const others = [...new Set(usable.filter((x) => x.id !== cur.id).flatMap((x) => graphemes(x.textbook)))].filter((p) => p !== parts[idx])
    return { parts, idx, options: shuffle([parts[idx], ...sample(others, 3)]) }
  }, [cur, usable])

  function pick(o) {
    if (filled) return
    if (o !== round.parts[round.idx]) { setWrong((w) => [...w, o]); return }
    setFilled(true)
    const next = [...res, { item_id: cur.id, correct: wrong.length === 0 }]
    setTimeout(() => {
      setFilled(false); setWrong([])
      if (i + 1 >= rounds.length) onDone(next); else { setRes(next); setI(i + 1) }
    }, 900)
  }
  return (
    <GameFrame title="Complete the Word" emoji="🔤" round={i + 1} total={rounds.length} onQuit={onQuit}>
      <div className="big-emoji pop" key={cur.id}>{cur.emoji}</div>
      <div className="blanks">
        {round.parts.map((p, k) => (
          <span key={k} className={`blank ${k === round.idx ? (filled ? 'filled' : 'empty') : ''}`}>{k === round.idx && !filled ? '?' : p}</span>
        ))}
      </div>
      <p className="hint">Which letter is missing?</p>
      <div className="opts">
        {round.options.map((o) => (
          <button key={o} className={`opt ${wrong.includes(o) ? 'bad' : ''}`} onClick={() => pick(o)}>{o}</button>
        ))}
      </div>
    </GameFrame>
  )
}

// 5. Make a Sentence: tap the words in the right order.
export function MakeSentence({ items, onDone, onQuit }) {
  const usable = useMemo(() => items.filter((x) => x.sentence), [items])
  const rounds = useRounds(usable, 4)
  const [i, setI] = useState(0)
  const [res, setRes] = useState([])
  const [answer, setAnswer] = useState([])
  const [tries, setTries] = useState(0)
  const [state, setState] = useState(null)   // good | bad
  const cur = rounds[i]
  const tokens = useMemo(() => {
    const t = cur.sentence.split(' ')
    let s = shuffle(t.map((w, k) => ({ w, k })))
    for (let n = 0; n < 5 && s.every((x, k) => x.k === k) && t.length > 1; n++) s = shuffle(s)
    return s
  }, [cur])

  const check = () => {
    const words = cur.sentence.split(' ')
    const built = answer.map((k) => words[k]).join(' ')
    if (built === cur.sentence) {
      setState('good')
      const next = [...res, { item_id: cur.id, correct: tries === 0 }]
      setTimeout(() => {
        setState(null); setAnswer([]); setTries(0)
        if (i + 1 >= rounds.length) onDone(next); else { setRes(next); setI(i + 1) }
      }, 1000)
    } else { setState('bad'); setTries((t) => t + 1); setTimeout(() => setState(null), 600) }
  }
  return (
    <GameFrame title="Make a Sentence" emoji="🧱" round={i + 1} total={rounds.length} onQuit={onQuit}>
      <div className="big-emoji small pop" key={cur.id}>{cur.emoji}</div>
      <p className="hint">Tap the words in the right order.</p>
      <div className={`sentence-line ${state || ''}`}>
        {answer.length === 0 && <span className="muted">Your sentence…</span>}
        {answer.map((k) => <button key={k} className="tok" onClick={() => setAnswer(answer.filter((x) => x !== k))}>{tokens.find((t) => t.k === k).w}</button>)}
      </div>
      <div className="opts tokens">
        {tokens.map((t) => <button key={t.k} className="tok pool" disabled={answer.includes(t.k)} onClick={() => setAnswer([...answer, t.k])}>{t.w}</button>)}
      </div>
      <button className="btn btn-green big" disabled={answer.length !== tokens.length || state === 'good'} onClick={check}>Check ✔</button>
    </GameFrame>
  )
}

// 6. Word Match (drag & drop): drag each word onto its picture.
export function WordMatch({ items, onDone, onQuit }) {
  const sets = useMemo(() => {
    const s = shuffle(items)
    return s.length >= 8 ? [s.slice(0, 4), s.slice(4, 8)] : [s.slice(0, Math.min(4, s.length))]
  }, [items])
  const [k, setK] = useState(0)
  const all = useRef([])
  const pairs = useMemo(() => sets[k].map((it) => ({ id: it.id, chip: it.textbook, target: { emoji: it.emoji } })), [sets, k])
  return (
    <GameFrame title="Word Match" emoji="🧩" round={k + 1} total={sets.length} onQuit={onQuit}>
      <DragMatch key={k} pairs={pairs} hint="Drag each word onto the right picture."
        onDone={(r) => { all.current = [...all.current, ...r]; if (k + 1 >= sets.length) onDone(all.current); else setK(k + 1) }} />
    </GameFrame>
  )
}

// 7. Boli Bridge (drag & drop): drag the home word onto the school word. Both are right!
export function BoliBridge({ items, onDone, onQuit }) {
  const pairs = useMemo(
    () => sample(items.filter((x) => x.home_example), 4).map((it) => ({ id: it.id, chip: it.home_example, target: { emoji: it.emoji, label: it.textbook } })),
    [items],
  )
  return (
    <GameFrame title="Boli Bridge" emoji="🌉" round={1} total={1} onQuit={onQuit}>
      <DragMatch pairs={pairs} hint="Drag the home word 🏠 onto the school word 📘. Both are right!" onDone={onDone} />
    </GameFrame>
  )
}

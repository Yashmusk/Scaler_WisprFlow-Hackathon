import { useEffect, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'
import { Confetti } from '../fx'
import { BoliBridge, CompleteWord, ListenPick, MakeSentence, MemoryFlip, PictureQuiz, WordMatch } from './Minigames'

const GAMES = [
  { id: 'quiz', C: PictureQuiz, emoji: '🖼️', name: 'Picture Quiz', desc: 'Pick the right word for the picture', color: '#ffe3ef', min: 4 },
  { id: 'listen', C: ListenPick, emoji: '🔊', name: 'Listen & Pick', desc: 'Hear Chintu, tap the picture', color: '#e0f7f3', min: 4 },
  { id: 'memory', C: MemoryFlip, emoji: '🃏', name: 'Memory Flip', desc: 'Match pictures with words', color: '#fff3c4', min: 4 },
  { id: 'complete', C: CompleteWord, emoji: '🔤', name: 'Complete the Word', desc: 'Fill in the missing letter', color: '#ece4ff', min: 4 },
  { id: 'sentence', C: MakeSentence, emoji: '🧱', name: 'Make a Sentence', desc: 'Put the words in order', color: '#ffe8d1', min: 2 },
  { id: 'match', C: WordMatch, emoji: '🧩', name: 'Word Match', desc: 'Drag words onto pictures', color: '#dcf7e6', min: 4 },
  { id: 'bridge', C: BoliBridge, emoji: '🌉', name: 'Boli Bridge', desc: 'Drag home words to school words', color: '#e0ecff', min: 3, needs: 'home_example' },
]

export default function Games({ kid, classId, onPoints }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [game, setGame] = useState(null)
  const [result, setResult] = useState(null)
  const [run, setRun] = useState(0)

  useEffect(() => {
    api.items(kid.id, classId).then(setData).catch((e) => setError(e.message))
  }, [kid.id, kid.language, classId])

  async function finished(results) {
    try {
      const r = await api.finishGame({ child_id: kid.id, class_id: classId || null, game: game.id, results })
      setResult({ ...r, name: game.name })
      onPoints()
    } catch (e) { setError(e.message); setGame(null) }
  }
  const pts = kid.points

  if (error && !data) return <div className="card error">{error}</div>
  if (!data) return <div className="center"><Chintu mood="sleepy" size={120} /></div>
  const items = data.items

  if (result) {
    return (
      <div className="result card pop">
        <Confetti key={result.earned} />
        <Chintu mood="wow" size={140} />
        <h2>{result.correct}/{result.total_answers} right! 🎉</h2>
        <div className="earned">+{result.earned} ⭐</div>
        {result.bonus > 0 && <p className="sub">Includes a +{result.bonus} finish bonus!</p>}
        {result.level_up && <div className="levelup pop">🏆 Level up! You are now a {result.points.title}!</div>}
        <div className="lvl"><span style={{ width: `${result.points.into_level}%` }} /></div>
        <p className="fine">{result.points.total} points · Level {result.points.level} {result.points.title}</p>
        <button className="btn btn-primary big" onClick={() => { setResult(null); setRun((n) => n + 1) }}>Play again ▶</button>
        <button className="btn btn-ghost big" onClick={() => { setResult(null); setGame(null) }}>More games</button>
      </div>
    )
  }

  if (game) {
    const G = game.C
    return <G key={run} items={items} tts={data.lang.tts} onDone={finished} onQuit={() => setGame(null)} />
  }

  return (
    <div className="games">
      <div className="card level-card">
        <Chintu mood="happy" size={90} />
        <div className="level-info">
          <h3>Level {pts.level} · {pts.title}</h3>
          <div className="lvl"><span style={{ width: `${pts.into_level}%` }} /></div>
          <small>{pts.total} ⭐ points · {100 - pts.into_level} more for the next level</small>
        </div>
      </div>
      <p className="sub">Win ⭐ for every right answer. Wrong answers are just practice, no points lost!</p>
      <div className="game-grid">
        {GAMES.map((g) => {
          const usable = g.needs ? items.filter((x) => x[g.needs]).length : items.length
          const locked = usable < g.min
          return (
            <button key={g.id} className="game-tile pop" style={{ background: g.color }} disabled={locked} onClick={() => setGame(g)}>
              <span className="gt-emoji">{g.emoji}</span>
              <b>{g.name}</b>
              <small>{locked ? 'Needs more words in this language' : g.desc}</small>
            </button>
          )
        })}
      </div>
      {error && <div className="error">{error}</div>}
    </div>
  )
}

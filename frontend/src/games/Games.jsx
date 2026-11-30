import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'
import { Confetti } from '../fx'
import { BoliBridge, CompleteWord, ListenPick, MakeSentence, MemoryFlip, PictureQuiz, TraceWord, WordMatch } from './Minigames'

const GAMES = [
  { id: 'quiz', C: PictureQuiz, emoji: '🖼️', name: 'Picture Quiz', desc: 'Pick the right word for the picture', color: '#ffe3ef', min: 4 },
  { id: 'listen', C: ListenPick, emoji: '🔊', name: 'Listen & Pick', desc: 'Hear Chintu, tap the picture', color: '#e0f7f3', min: 4 },
  { id: 'memory', C: MemoryFlip, emoji: '🃏', name: 'Memory Flip', desc: 'Match pictures with words', color: '#fff3c4', min: 4 },
  { id: 'complete', C: CompleteWord, emoji: '🔤', name: 'Complete the Word', desc: 'Fill in the missing letter', color: '#ece4ff', min: 4 },
  { id: 'sentence', C: MakeSentence, emoji: '🧱', name: 'Make a Sentence', desc: 'Put the words in order', color: '#ffe8d1', min: 2 },
  { id: 'match', C: WordMatch, emoji: '🧩', name: 'Word Match', desc: 'Drag words onto pictures', color: '#dcf7e6', min: 4 },
  { id: 'trace', C: TraceWord, emoji: '✍️', name: 'Trace the Word', desc: 'Trace the word with your finger', color: '#fff0d6', min: 3 },
  { id: 'bridge', C: BoliBridge, emoji: '🌉', name: 'Boli Bridge', desc: 'Drag home words to school words', color: '#e0ecff', min: 3, needs: 'home_example' },
]

const HI = {
  quiz: 'तस्वीर क्विज़', listen: 'सुनो और चुनो', memory: 'याद का खेल', complete: 'शब्द पूरा करो',
  sentence: 'वाक्य बनाओ', match: 'शब्द मिलाओ', trace: 'शब्द पर लिखो', bridge: 'बोली का पुल',
}
const GBY = Object.fromEntries(GAMES.map((g) => [g.id, g]))
const stars = (n) => '⭐'.repeat(n || 0)

// The teacher's homework: games to play and words to talk about with Chintu. Submit when everything is done.
function Homework({ list, play, onTalk, submit, busy }) {
  if (!list.length) return null
  return (
    <div className="card hw-card">
      <h3>📝 होमवर्क · Homework</h3>
      {list.map((h) => (
        <div key={h.id} className="hw">
          <div className="hw-head"><b>{h.title}</b><small>{h.teacher}{h.due ? ` · ${h.due} तक` : ''}</small></div>
          {h.note && <p className="sub">💡 {h.note}</p>}
          <ul className="hw-tasks">
            {h.games.map((g) => (
              <li key={g.id} className={g.done ? 'done' : ''}>
                <span>{g.done ? '✅' : '⬜'} {GBY[g.id]?.emoji} {HI[g.id]}</span>
                {!g.done && !h.submission && <button className="btn btn-primary small" onClick={() => play(GBY[g.id])}>खेलो ▶</button>}
              </li>
            ))}
            {h.words.map((w) => (
              <li key={w.item_id} className={w.done ? 'done' : ''}>
                <span>{w.done ? '✅' : '⬜'} 💬 {w.emoji} {w.word}: चिंटू से बात करो</span>
                {!w.done && !h.submission && <button className="btn btn-teal small" onClick={onTalk}>बात करो</button>}
              </li>
            ))}
          </ul>
          {h.submission ? (
            h.submission.reviewed
              ? <div className="reviewed">{stars(h.submission.stars)} {h.submission.teacher_note && <span>“{h.submission.teacher_note}”</span>}</div>
              : <div className="ok-msg">📤 जमा हो गया! टीचर देखेंगे।</div>
          ) : (
            <button className="btn btn-green" disabled={!h.ready || busy === h.id} onClick={() => submit(h.id)}>
              {h.ready ? '📤 होमवर्क जमा करो' : 'पहले सारे काम पूरे करो'}
            </button>
          )}
        </div>
      ))}
    </div>
  )
}

export default function Games({ kid, classId, onPoints, onTalk, streak }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [game, setGame] = useState(null)
  const [result, setResult] = useState(null)
  const [run, setRun] = useState(0)
  const [hw, setHw] = useState([])
  const [busy, setBusy] = useState(null)
  const loadHw = useCallback(() => api.kidHomework(kid.id).then(setHw).catch(() => {}), [kid.id])
  useEffect(() => { loadHw() }, [loadHw])
  async function submitHw(id) {
    setBusy(id)
    try { await api.submitHomework(id, kid.id); await loadHw() } catch (e) { setError(e.message) } finally { setBusy(null) }
  }

  useEffect(() => {
    api.items(kid.id, classId).then(setData).catch((e) => setError(e.message))
  }, [kid.id, kid.language, classId])

  async function finished(results) {
    try {
      const r = await api.finishGame({ child_id: kid.id, class_id: classId || null, game: game.id, results })
      setResult({ ...r, name: game.name })
      onPoints()
      loadHw()
    } catch (e) { setError(e.message); setGame(null) }
  }
  const pts = kid.points
  useEffect(() => { window.scrollTo({ top: 0 }) }, [game, result, run])

  if (error && !data) return <div className="card error">{error}</div>
  if (!data) return <div className="center"><Chintu mood="sleepy" size={120} /></div>
  const items = data.items

  if (result) {
    return (
      <div className="result card pop">
        <Confetti key={result.earned} />
        <Chintu mood="wow" size={140} />
        <h2>{result.correct}/{result.total_answers} सही! 🎉</h2>
        <div className="earned">+{result.earned} ⭐</div>
        {result.bonus > 0 && <p className="sub">Includes a +{result.bonus} finish bonus!</p>}
        {result.level_up && <div className="levelup pop">🏆 Level up! You are now a {result.points.title}!</div>}
        <div className="lvl"><span style={{ width: `${result.points.into_level}%` }} /></div>
        <p className="fine">{result.points.total} points · Level {result.points.level} {result.points.title}</p>
        <button className="btn btn-primary big" onClick={() => { setResult(null); setRun((n) => n + 1) }}>फिर से खेलें ▶</button>
        <button className="btn btn-ghost big" onClick={() => { setResult(null); setGame(null) }}>और खेल</button>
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
      {streak && (
        <div className="card goal-card">
          <b>🔥 {streak.streak} दिन लगातार</b>
          <span>आज के काम: {streak.talked ? '✅' : '⬜'} चिंटू से बात · {streak.played ? '✅' : '⬜'} एक खेल</span>
          {streak.goal_met && <span className="pill good">🎉 आज का लक्ष्य पूरा!</span>}
        </div>
      )}
      <Homework list={hw} play={setGame} onTalk={onTalk} submit={submitHw} busy={busy} />
      <p className="sub">हर सही जवाब पर ⭐ जीतो। गलत जवाब सिर्फ़ अभ्यास हैं, कोई ⭐ नहीं कटता!</p>
      <div className="game-grid">
        {GAMES.map((g) => {
          const usable = g.needs ? items.filter((x) => x[g.needs]).length : items.length
          const locked = usable < g.min
          return (
            <button key={g.id} className="game-tile pop" style={{ background: g.color }} disabled={locked} onClick={() => setGame(g)}>
              <span className="gt-emoji">{g.emoji}</span>
              <b>{HI[g.id]}</b>
              <small>{g.name} · {locked ? 'Needs more words in this language' : g.desc}</small>
            </button>
          )
        })}
      </div>
      {error && <div className="error">{error}</div>}
    </div>
  )
}

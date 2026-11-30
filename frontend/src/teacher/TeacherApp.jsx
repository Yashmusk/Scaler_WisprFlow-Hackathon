import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import Chintu from '../Chintu'
import { Bubbles, Logo } from '../fx'
import FlowTip from '../FlowTip'
import InstallCard from '../Install'

const KEY = 'bolona.teacher'
const DIALECTS = ['bhojpuri', 'maithili', 'marwari', 'haryanvi', 'awadhi', 'other']

// ---------- login (dev stage: any details work, nothing is checked yet) ----------
function Login({ onIn, onDemo }) {
  const [f, setF] = useState({ name: '', email: '', password: '' })
  const [error, setError] = useState(() => { const n = sessionStorage.getItem('bolona.notice'); sessionStorage.removeItem('bolona.notice'); return n || '' })
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  async function submit(e) {
    e.preventDefault()
    setError('')
    try { onIn(await api.teacherLogin(f)) } catch (err) { setError(err.message) }
  }
  return (
    <form className="welcome card pop teacher-login" onSubmit={submit}>
      <Chintu mood="happy" size={120} />
      <h2>Teacher login</h2>
      <p className="sub">See which words your class finds hard — and where they get stuck.</p>
      <div className="dev-banner">🛠 Development build: sign-in is not enforced yet. Any details will work.</div>
      <label htmlFor="tname">Your name</label>
      <input id="tname" value={f.name} onChange={set('name')} placeholder="e.g. Meena Sharma" required />
      <label htmlFor="temail">Email</label>
      <input id="temail" type="email" value={f.email} onChange={set('email')} placeholder="teacher@school.in" />
      <label htmlFor="tpass">Password</label>
      <input id="tpass" type="password" value={f.password} onChange={set('password')} placeholder="••••••••" />
      {error && <div className="error">{error}</div>}
      <button className="btn btn-primary big" disabled={!f.name.trim()}>Sign in →</button>
      <button type="button" className="btn btn-ghost big" onClick={async () => { try { onDemo(await api.demoSeed()) } catch (err) { setError(err.message) } }}>
        👀 Try the demo class (already filled with students)
      </button>
    </form>
  )
}

// ---------- copy / share a class code ----------
function CodeShare({ code, name }) {
  const [copied, setCopied] = useState(false)
  const text = `Join my class "${name}" on Bolona! Open ${location.origin} and enter class code ${code}`
  async function copy() {
    try { await navigator.clipboard.writeText(code) } catch {
      const t = document.createElement('textarea'); t.value = code; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove()
    }
    setCopied(true); setTimeout(() => setCopied(false), 1800)
  }
  const share = () => (navigator.share ? navigator.share({ title: 'Join my class on Bolona', text }).catch(() => {}) : window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, '_blank', 'noopener'))
  return (
    <span className="share">
      <button type="button" className="btn btn-teal small" onClick={copy}>{copied ? '✓ Copied!' : '📋 Copy code'}</button>
      <button type="button" className="btn btn-green small" onClick={share}>📤 Share</button>
    </span>
  )
}

// ---------- class list ----------
function Classes({ teacher, subjects, langs, onOpen }) {
  const [classes, setClasses] = useState(null)
  const [form, setForm] = useState({ name: '', subject: 'evs', language: 'hi' })
  const [error, setError] = useState('')
  const load = useCallback(() => api.teacherClasses(teacher.teacher_id).then(setClasses).catch((e) => setError(e.message)), [teacher.teacher_id])
  useEffect(() => { load() }, [load])

  async function create(e) {
    e.preventDefault()
    setError('')
    try { await api.createClass(teacher.teacher_id, form); setForm({ ...form, name: '' }); load() } catch (err) { setError(err.message) }
  }
  const subjName = (id) => (subjects.find((s) => s.id === id) || { name: id }).name
  const langName = (code) => (langs.find((l) => l.code === code) || { name: code }).name

  return (
    <div className="t-wrap">
      <div className="card">
        <h2>Your classes</h2>
        <p className="sub">Each class gets a code. Children type it in the Bolona app to join, and you see only your class.</p>
        {classes === null ? <p className="muted">Loading…</p> : classes.length === 0 ? <p className="muted">No class yet. Create your first one below.</p> : (
          <div className="class-grid">
            {classes.map((c) => (
              <div key={c.id} className="class-item">
                <button className="class-card" onClick={() => onOpen(c.id)}>
                  <span className="subject-badge">{subjName(c.subject)}</span>
                  <small>📘 Class language: {langName(c.language)}</small>
                  <b>{c.name}</b>
                  <span className="code">{c.code}</span>
                  <small>{c.students} student{c.students === 1 ? '' : 's'}</small>
                </button>
                <CodeShare code={c.code} name={c.name} />
              </div>
            ))}
          </div>
        )}
      </div>
      <InstallCard what="Bolona Teacher" />
      <form className="card inline-form" onSubmit={create}>
        <h3>＋ New class</h3>
        <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Class name (e.g. 3-A)" maxLength={60} required />
        <select value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })} title="Language taught in class. Chintu chats in each child's home boli and teaches the words of this language.">
          {langs.filter((l) => l.level === 'full').map((l) => <option key={l.code} value={l.code}>📘 {l.native} · {l.name}</option>)}
        </select>
        <select value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })}>
          {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
        </select>
        <button className="btn btn-primary" disabled={!form.name.trim()}>Create class</button>
        {error && <div className="error">{error}</div>}
      </form>
    </div>
  )
}

// ---------- class dashboard ----------
function Buckets({ b }) {
  const total = b.knows_both + b.concept_not_word + b.not_yet
  if (!total) return <span className="muted">No answers yet</span>
  const seg = (n, cls, label) => n > 0 && <span className={`seg ${cls}`} style={{ flex: n }} title={`${label}: ${n}`}>{n}</span>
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
      {w.source === 'elder' && <span className="pill">👵 {w.who}</span>}
      {w.votes.map((v, i) => (
        <span key={i} className={`pill ${v.verdict === 'incorrect' ? 'warn' : 'good'}`}>
          {v.verdict === 'correct' ? '👍' : '👎'} {v.voter}{v.suggestion ? ` says: ${v.suggestion}` : ''}
        </span>
      ))}
      {w.votes.length === 0 && <span className="pill">⏳ waiting for family</span>}
      <select value={dialect} onChange={(e) => setDialect(e.target.value)}>
        {DIALECTS.map((d) => <option key={d}>{d}</option>)}
      </select>
      <button className="btn btn-green small" onClick={() => act(true)}>✓ Add</button>
      <button className="btn btn-ghost small" onClick={() => act(false)}>✕</button>
    </li>
  )
}

const GAME_NAMES = { quiz: '🖼️ Picture Quiz', listen: '🔊 Listen & Pick', memory: '🃏 Memory Flip', complete: '🔤 Complete the Word', sentence: '🧱 Make a Sentence', match: '🧩 Word Match', bridge: '🌉 Boli Bridge', trace: '✍️ Trace the Word' }

// What the AI flagged (a child called an umbrella a cat, or said something clearly wrong): the teacher decides.
function Review({ teacher, items, onDone }) {
  const act = async (id, action) => { await api.resolveFlag(id, { teacher_id: teacher.teacher_id, action }); onDone() }
  if (!items.length) return null
  return (
    <div className="card review-card">
      <h3>🔎 Needs your review</h3>
      <p className="sub">Chintu wasn't sure about these answers. Is the child mixed up, or did the AI get it wrong?</p>
      {items.map((f) => (
        <div key={f.id} className="review-row">
          <div>
            <b>{f.child}</b> · {f.emoji} {f.word}
            <div className="quote">{f.note}</div>
            <small>{f.kind === 'confusion' ? 'Called it something else' : 'AI concern'} · {f.at} UTC</small>
          </div>
          <div className="helplines">
            <button className="btn btn-green small" onClick={() => act(f.id, 'ok')}>✓ That's fine</button>
            <button className="btn btn-red small" onClick={() => act(f.id, 'wrong')}>✗ Real mix-up · teach again</button>
            <button className="btn btn-ghost small" onClick={() => act(f.id, 'dismiss')}>Dismiss</button>
          </div>
        </div>
      ))}
    </div>
  )
}

// Words and concepts the teacher adds: Chintu teaches them to each child, using what he remembers about that child.
function CustomWords({ teacher, classId, students, onChange }) {
  const blank = { word: '', meaning: '', emoji: '', kind: 'homework', note: '', child_id: '' }
  const [list, setList] = useState([])
  const [f, setF] = useState(blank)
  const [error, setError] = useState('')
  const load = useCallback(() => api.customWords(classId, teacher.teacher_id).then(setList).catch(() => {}), [classId, teacher.teacher_id])
  useEffect(() => { load() }, [load])

  async function add(e) {
    e.preventDefault()
    setError('')
    try { await api.addCustomWord(classId, { teacher_id: teacher.teacher_id, ...f, child_id: f.child_id || null }); setF(blank); load(); onChange() } catch (err) { setError(err.message) }
  }
  async function remove(id) { await api.deleteCustomWord(classId, id, teacher.teacher_id); load(); onChange() }
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  return (
    <div className="card">
      <h3>📚 Words for Chintu to teach</h3>
      <p className="sub">Add homework words or a concept. Chintu brings them up first with each child, in their own boli, and shapes the chat around what he remembers about that child.</p>
      <form className="custom-form" onSubmit={add}>
        <input value={f.word} onChange={set('word')} placeholder="Word or concept (e.g. बरसाती)" maxLength={40} required />
        <input value={f.meaning} onChange={set('meaning')} placeholder="Meaning in English (optional)" maxLength={60} />
        <input value={f.emoji} onChange={set('emoji')} placeholder="Emoji 🧥 (optional)" maxLength={8} />
        <select value={f.kind} onChange={set('kind')}><option value="homework">📝 Homework</option><option value="concept">💡 Concept</option></select>
        <select value={f.child_id} onChange={set('child_id')}>
          <option value="">👥 Whole class</option>
          {students.map((s) => <option key={s.id} value={s.id}>{s.avatar} {s.name} only</option>)}
        </select>
        <textarea value={f.note} onChange={set('note')} placeholder="What should Chintu focus on? (e.g. Ask when they wear it, and how it is different from an umbrella)" maxLength={300} rows={2} />
        <button className="btn btn-primary" disabled={!f.word.trim()}>＋ Add for Chintu</button>
      </form>
      {error && <div className="error">{error}</div>}
      {list.length > 0 && (
        <ul className="newwords">
          {list.map((w) => (
            <li key={w.id} className="newword">
              <span className="heard">{w.emoji} {w.word}</span>
              <span className="pill">{w.kind === 'concept' ? '💡 Concept' : '📝 Homework'}</span>
              <span className="muted">{w.assigned_name}</span>
              <span className="pill good">✓ {w.mastered_by} mastered</span>
              {w.note && <small className="muted">“{w.note}”</small>}
              <button className="btn btn-ghost small" onClick={() => remove(w.id)}>Remove</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

const STATUS = { not_started: '⏳ Not started', in_progress: '🟡 In progress', ready: '🟢 Done, not submitted', submitted: '📤 Submitted' }

// Homework: games to play + keywords and a concept; students submit; the teacher reviews with stars and a note.
function HomeworkPanel({ teacher, classId, students }) {
  const blank = { kind: 'keywords', title: '', note: '', keywords: '', games: [], due: '', child_id: '' }
  const [list, setList] = useState([])
  const [f, setF] = useState(blank)
  const [rev, setRev] = useState({})
  const [error, setError] = useState('')
  const load = useCallback(() => api.homeworkList(classId, teacher.teacher_id).then(setList).catch(() => {}), [classId, teacher.teacher_id])
  useEffect(() => { load() }, [load])
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const toggle = (g) => setF({ ...f, games: f.games.includes(g) ? f.games.filter((x) => x !== g) : [...f.games, g] })

  async function add(e) {
    e.preventDefault()
    setError('')
    try {
      await api.createHomework(classId, {
        teacher_id: teacher.teacher_id, kind: f.kind, title: f.title, note: f.note, games: f.games, due: f.due || null, child_id: f.child_id || null,
        keywords: f.keywords.split(/[\n,]/).map((s) => s.trim()).filter(Boolean),
      })
      setF(blank); load()
    } catch (err) { setError(err.message) }
  }
  async function send(sid) {
    const r = rev[sid] || {}
    if (!r.stars) return
    await api.reviewHomework(sid, { teacher_id: teacher.teacher_id, stars: r.stars, note: r.note || '' })
    load()
  }
  const setR = (sid, patch) => setRev({ ...rev, [sid]: { ...(rev[sid] || {}), ...patch } })

  return (
    <div className="card">
      <h3>📝 Homework</h3>
      <p className="sub">Pick games to play today, add keywords and a concept for Chintu to teach. Students submit when they are done; you review and send stars and a note, which pops up for them.</p>
      <form className="custom-form" onSubmit={add}>
        <div className="game-picks">
          <label className={`pick ${f.kind === 'keywords' ? 'on' : ''}`}><input type="radio" name="hwkind" checked={f.kind === 'keywords'} onChange={() => setF({ ...f, kind: 'keywords' })} /> 🖼️ Keywords (picture cards)</label>
          <label className={`pick ${f.kind === 'concept' ? 'on' : ''}`}><input type="radio" name="hwkind" checked={f.kind === 'concept'} onChange={() => setF({ ...f, kind: 'concept' })} /> 💡 Concept (Chintu explains it first)</label>
        </div>
        <input value={f.title} onChange={set('title')} placeholder={f.kind === 'concept' ? 'Concept name (e.g. Transpiration, Photosynthesis)' : 'Title (e.g. Rainy day words)'} maxLength={80} required />
        <input type="date" value={f.due} onChange={set('due')} title="Due date (optional)" />
        <select value={f.child_id} onChange={set('child_id')}>
          <option value="">👥 Whole class</option>
          {students.map((s) => <option key={s.id} value={s.id}>{s.avatar} {s.name} only</option>)}
        </select>
        <div className="game-picks">
          {Object.entries(GAME_NAMES).map(([id, name]) => (
            <label key={id} className={`pick ${f.games.includes(id) ? 'on' : ''}`}>
              <input type="checkbox" checked={f.games.includes(id)} onChange={() => toggle(id)} /> {name}
            </label>
          ))}
        </div>
        {f.kind === 'keywords' && <textarea value={f.keywords} onChange={set('keywords')} placeholder="Keywords for Chintu to teach (one per line or comma separated)" rows={2} />}
        <textarea value={f.note} onChange={set('note')} maxLength={400} rows={2}
          placeholder={f.kind === 'concept' ? 'Explain it your way, or leave empty and Chintu explains it simply (e.g. Plants lose water through tiny holes in their leaves)' : 'What should Chintu focus on? (e.g. Ask when they wear a raincoat and how it differs from an umbrella)'} />
        {f.kind === 'concept' && <p className="fine">Chintu explains the concept first (no picture cards), then sends the child to the games you ticked above.</p>}
        <button className="btn btn-primary" disabled={!f.title.trim()}>＋ Give homework</button>
      </form>
      {error && <div className="error">{error}</div>}

      {list.map((h) => (
        <div key={h.id} className="hw-teacher">
          <div className="hw-head">
            <b>{h.title}</b> <span className="pill">{h.assigned_name}</span>{h.due && <span className="pill">Due {h.due}</span>}
            {h.to_review > 0 && <span className="pill warn">{h.to_review} to review</span>}
            <button className="btn btn-ghost small" onClick={() => api.deleteHomework(classId, h.id, teacher.teacher_id).then(load)}>Remove</button>
          </div>
          <small className="muted">{h.games.map((g) => GAME_NAMES[g]).join(' · ')}{h.keywords.length ? ` · Words: ${h.keywords.join(', ')}` : ''}{h.note ? ` · “${h.note}”` : ''}</small>
          {h.students.map((s) => (
            <div key={s.id} className="hw-student">
              <div><b>{s.avatar} {s.name}</b> <span className="pill">{STATUS[s.status]}</span></div>
              {s.submission && (
                <div className="hw-sub">
                  <small className="muted">
                    {Object.entries(s.submission.snapshot.games).map(([g, v]) => `${GAME_NAMES[g] || g}: ${v.correct}/${v.answers}`).join(' · ')}
                    {s.submission.snapshot.words.length > 0 && ` · Words: ${s.submission.snapshot.words.map((w) => `${w.word}${w.mastered ? ' ✓' : ''}`).join(', ')}`}
                  </small>
                  {s.submission.reviewed ? (
                    <div className="reviewed">Sent: {'⭐'.repeat(s.submission.stars)} {s.submission.teacher_note && `“${s.submission.teacher_note}”`}</div>
                  ) : (
                    <div className="review-box">
                      <span className="star-pick">{[1, 2, 3, 4, 5].map((n) => (
                        <button type="button" key={n} className={(rev[s.submission.id]?.stars || 0) >= n ? 'on' : ''} onClick={() => setR(s.submission.id, { stars: n })}>⭐</button>
                      ))}</span>
                      <input placeholder="A note for the student (shows as a popup)" maxLength={300} value={rev[s.submission.id]?.note || ''} onChange={(e) => setR(s.submission.id, { note: e.target.value })} />
                      <button className="btn btn-green small" disabled={!rev[s.submission.id]?.stars} onClick={() => send(s.submission.id)}>Send review</button>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}

function Dashboard({ teacher, classId, onBack, langs }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const load = useCallback(() => api.classDashboard(classId, teacher.teacher_id).then(setData).catch((e) => setError(e.message)), [classId, teacher.teacher_id])
  useEffect(() => { load() }, [load])

  if (error) return <div className="card error">{error}</div>
  if (!data) return <div className="card">Loading…</div>
  const top = data.items.filter((i) => i.pre_teach_score > 0).slice(0, 4)
  const nm = (code) => (langs.find((l) => l.code === code) || { name: code }).name

  return (
    <div className="t-wrap">
      <div className="t-head">
        <button className="btn btn-ghost small" onClick={onBack}>← All classes</button>
        <h2>{data.class.name} <span className="subject-badge">{data.class.subject.toUpperCase()}</span> <span className="subject-badge lang">📘 {nm(data.class.language)}</span></h2>
        <div className="code-box" title="Children enter this code to join">Class code <b>{data.class.code}</b></div>
        <CodeShare code={data.class.code} name={data.class.name} />
        <button className="btn btn-ghost small" onClick={load}>↻ Refresh</button>
        <a className="btn btn-ghost small" href={`/api/class/${classId}/report.csv?teacher_id=${teacher.teacher_id}`} download>⬇ Report (CSV)</a>
      </div>

      <div className="kpis">
        <div className="kpi k1"><b>{data.children}</b><span>students joined</span></div>
        <div className="kpi k2"><b>{data.items.reduce((n, i) => n + i.mastered, 0)}</b><span>words mastered</span></div>
        <div className="kpi k3"><b>{data.new_words.length}</b><span>new home words to review</span></div>
      </div>

      <Review teacher={teacher} items={data.review} onDone={load} />

      {data.safety.length > 0 && (
        <div className="card danger-card">
          <h3>🚨 Safety alerts — please check in with these children</h3>
          {data.safety.map((a) => (
            <div key={a.id} className="alert-row"><b>{a.child}</b> · {a.category === 'self_harm' ? 'worrying words' : 'may be unsafe'}<div className="quote">“{a.quote}”</div><small>{a.at} UTC · their family was also told</small></div>
          ))}
          <p className="fine">Follow your school's child-protection policy. Childline 1098 · Tele-MANAS 14416.</p>
        </div>
      )}

      {(data.insights.needs_support.length > 0 || data.insights.quiet_achievers.length > 0) && (
        <div className="insights">
          {data.insights.needs_support.length > 0 && (
            <div className="card warn-card">
              <h3>⚠️ Needs support</h3>
              {data.insights.needs_support.map((s) => (
                <div key={s.id} className="insight"><b>{s.avatar} {s.name}</b><ul>{s.reasons.map((r) => <li key={r}>{r}</li>)}</ul></div>
              ))}
            </div>
          )}
          {data.insights.quiet_achievers.length > 0 && (
            <div className="card star-card">
              <h3>🌟 Quiet achievers</h3>
              {data.insights.quiet_achievers.map((s) => <div key={s.id} className="insight"><b>{s.avatar} {s.name}</b><p>{s.note}</p></div>)}
            </div>
          )}
        </div>
      )}

      {Object.keys(data.games).length > 0 && (
        <div className="card">
          <h3>🎲 Game performance (class)</h3>
          <div className="game-stats">
            {Object.entries(data.games).map(([g, v]) => (
              <div key={g} className="gstat"><span>{GAME_NAMES[g] || g}</span><div className="bar"><span className="seg ok" style={{ flex: v.accuracy || 0.01 }}>{v.accuracy}%</span><span style={{ flex: 100 - v.accuracy }} /></div><small>{v.answers} answers</small></div>
            ))}
          </div>
        </div>
      )}

      {top.length > 0 && (
        <div className="card pre">
          <h3>📌 Pre-teach before this chapter</h3>
          <p>{top.map((i) => (
            <span key={i.id} className="pill">{i.emoji} {i.textbook}{Object.keys(i.dialect_words)[0] && <em> — kids say {Object.keys(i.dialect_words)[0].split(' (')[0]}</em>}</span>
          ))}</p>
        </div>
      )}

      <div className="legend">
        <span><i className="seg ok" /> Knows concept + word</span>
        <span><i className="seg word" /> Knows concept, missing word → vocabulary job</span>
        <span><i className="seg concept" /> Not yet → teach the concept</span>
      </div>

      <div className="card scroll">
        <table className="words">
          <thead><tr><th>Word</th><th>Children</th><th>Home words used</th><th>Mastered</th><th>Stumbled</th></tr></thead>
          <tbody>
            {data.items.map((i) => (
              <tr key={i.id}>
                <td><span className="emo">{i.emoji}</span> <b>{i.textbook}</b> <span className="muted">{i.meaning}</span></td>
                <td><Buckets b={i.buckets} /></td>
                <td>{Object.entries(i.dialect_words).map(([w, n]) => <span key={w} className="pill">{w} ×{n}</span>)}</td>
                <td>{i.mastered}</td><td>{i.stumbled}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <HomeworkPanel teacher={teacher} classId={classId} students={data.students} />

      <CustomWords teacher={teacher} classId={classId} students={data.students} onChange={load} />

      <div className="card">
        <h3>🧒 Students</h3>
        {data.students.length === 0 ? <p className="muted">Nobody has joined yet. Share the class code <b>{data.class.code}</b>.</p> : (
          <div className="student-grid">
            {data.students.map((s) => (
              <div key={s.id} className="student">
                <div className="student-top"><span className="s-av">{s.avatar}</span><b>{s.name}</b><small>🏠 {nm(s.language)} → 📘 {nm(s.class_language)}</small></div>
                <div className="student-stats"><span>🏆 {s.points} pts · {s.level}</span><span>🎯 {s.accuracy === null ? 'no games yet' : `${s.accuracy}% in games`}</span></div>
                <div className="student-stats"><span>⭐ {s.mastered} mastered</span><span>💬 {s.turns} chats</span></div>
                {s.gap_words.length > 0 && <div className="muted">Knows the idea, missing the school word: {s.gap_words.join(', ')}</div>}
                {s.stuck_on.length > 0 && <div className="stuck">Stuck on: {s.stuck_on.map((w) => <span key={w} className="pill warn">{w}</span>)}</div>}
                {s.home_words.length > 0 && <div className="muted">Home words: {s.home_words.join(', ')}</div>}
                {s.flags.length > 0 && <div className="stuck">🔎 To review: {s.flags.map((x) => <span key={x.id} className="pill warn" title={x.note}>“{x.said}”</span>)}</div>}
                {s.unknown_words.length > 0 && <div className="muted">Unknown words: {s.unknown_words.map((x) => `“${x.heard}” (${x.word})`).join(', ')}</div>}
                {s.memory && <div className="mem">🧠 {s.memory}</div>}
                <small className="muted">{s.last_active ? `Last active ${s.last_active} UTC` : 'Not started'}</small>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card">
        <h3>🆕 New home words heard</h3>
        <p className="muted">Words Chintu couldn't match — from children and grandparents' calls. Families are asked "is this right in your boli?" and their answers show here. Approve a word and it's recognised from now on.</p>
        {data.new_words.length === 0 ? <p className="muted">None yet.</p> : <ul className="newwords">{data.new_words.map((w) => <NewWord key={w.id} w={w} onDone={load} />)}</ul>}
      </div>
    </div>
  )
}

export default function TeacherApp() {
  const [teacher, setTeacher] = useState(() => { try { return JSON.parse(localStorage.getItem(KEY)) } catch { return null } })
  const [subjects, setSubjects] = useState([])
  const [langs, setLangs] = useState([])
  const [classId, setClassId] = useState(null)
  useEffect(() => { api.subjects().then(setSubjects).catch(() => {}); api.languages().then(setLangs).catch(() => {}) }, [])

  const login = (t) => { localStorage.setItem(KEY, JSON.stringify(t)); setTeacher(t) }
  const logout = () => { localStorage.removeItem(KEY); setTeacher(null); setClassId(null) }

  return (
    <div className="teacher-shell">
      <Bubbles />
      {teacher && (
        <FlowTip
          id="teacher" title="🎙 Talk instead of typing" get="Get Wispr Flow" ok="Maybe later"
          body="Use Wispr Flow to dictate homework titles, notes and feedback instead of typing: click any text box, press the Flow key and speak in Hindi, Hinglish or English. It is optional; everything here works without it."
        />
      )}
      <header className="kid-top">
        <div className="t-brand"><Logo /><span className="t-tag">for teachers</span></div>
        {teacher && <button className="me-chip" onClick={logout}>👩‍🏫 {teacher.name} · Sign out</button>}
      </header>
      <main className="kid-main wide">
        {!teacher ? <Login onIn={login} onDemo={(d) => { login({ teacher_id: d.teacher_id, name: d.name }); setClassId(d.class_id) }} />
          : classId ? <Dashboard teacher={teacher} classId={classId} langs={langs} onBack={() => setClassId(null)} />
          : <Classes teacher={teacher} subjects={subjects} langs={langs} onOpen={setClassId} />}
      </main>
    </div>
  )
}

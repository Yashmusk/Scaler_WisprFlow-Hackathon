import { useMemo } from 'react'

const COLORS = ['#ff5fa2', '#ffd23f', '#19c7b2', '#8b5cf6', '#ff9f1c', '#4cc9f0']

// Floating soap bubbles behind everything.
export function Bubbles() {
  const bubbles = useMemo(
    () => Array.from({ length: 14 }, (_, i) => ({
      left: `${(i * 73) % 100}%`, size: 24 + ((i * 37) % 70), delay: `${-(i * 1.7) % 18}s`, dur: `${14 + ((i * 5) % 12)}s`,
      color: COLORS[i % COLORS.length],
    })), [])
  return (
    <div className="bubbles" aria-hidden="true">
      {bubbles.map((b, i) => (
        <span key={i} style={{ left: b.left, width: b.size, height: b.size, animationDelay: b.delay, animationDuration: b.dur, '--c': b.color }} />
      ))}
    </div>
  )
}

// A burst of confetti; remount with a new `key` to fire it again.
export function Confetti({ n = 40 }) {
  const bits = useMemo(
    () => Array.from({ length: n }, () => ({
      x: Math.random() * 100, dx: (Math.random() - 0.5) * 160, rot: Math.random() * 720, delay: Math.random() * 0.25,
      c: COLORS[Math.floor(Math.random() * COLORS.length)], r: Math.random() > 0.5 ? '50%' : '3px',
    })), [n])
  return (
    <div className="confetti" aria-hidden="true">
      {bits.map((b, i) => (
        <i key={i} style={{ left: `${b.x}%`, background: b.c, borderRadius: b.r, animationDelay: `${b.delay}s`, '--dx': `${b.dx}px`, '--rot': `${b.rot}deg` }} />
      ))}
    </div>
  )
}

// The wordmark: each letter bounces in its own colour.
export function Logo({ size = 'md' }) {
  return (
    <span className={`logo logo-${size}`} aria-label="Bolona">
      {'Bolona'.split('').map((ch, i) => (
        <b key={i} style={{ color: COLORS[i % COLORS.length], animationDelay: `${i * 0.12}s` }}>{ch}</b>
      ))}
    </span>
  )
}

// Grouped language picker used by the kid login, profile, and elders form.
export function LangSelect({ langs, value, onChange, id, levels }) {
  if (levels) langs = langs.filter((l) => levels.includes(l.level))
  const group = (level) => langs.filter((l) => l.level === level)
  const opt = (l) => <option key={l.code} value={l.code}>{l.native} · {l.name}</option>
  return (
    <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
      {group('dialect').length > 0 && <optgroup label="Hindi-belt boli (घर की बोली)">{group('dialect').map(opt)}</optgroup>}
      <optgroup label="Languages">{langs.filter((l) => l.level === 'full').map(opt)}</optgroup>
      {group('ai').length > 0 && <optgroup label="More (smarter with an AI key)">{group('ai').map(opt)}</optgroup>}
    </select>
  )
}

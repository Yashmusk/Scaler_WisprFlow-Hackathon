// Chintu: a simple SVG character. `mood` changes the face; `talking` animates the mouth.
export default function Chintu({ mood = 'happy', talking = false, size = 120 }) {
  const mouth = {
    happy: 'M44 74 Q60 88 76 74',
    confused: 'M46 80 Q60 72 74 80',
    wow: null,
  }[mood]
  return (
    <svg className={`chintu ${talking ? 'talking' : ''}`} width={size} height={size} viewBox="0 0 120 120" aria-label="Chintu">
      <circle cx="60" cy="64" r="44" fill="#fcd9b6" stroke="#7c2d12" strokeWidth="3" />
      {/* hair + cap */}
      <path d="M18 54 Q22 18 60 18 Q98 18 102 54 Q84 40 60 42 Q36 40 18 54Z" fill="#1f2937" />
      <path d="M26 40 Q60 6 94 40 L100 44 Q60 30 20 44Z" fill="#f97316" />
      <circle cx="60" cy="16" r="5" fill="#0d9488" />
      {/* eyes */}
      <circle cx="44" cy="60" r="6" fill="#1f2937" />
      <circle cx="76" cy="60" r="6" fill="#1f2937" />
      <circle cx="46" cy="58" r="2" fill="#fff" />
      <circle cx="78" cy="58" r="2" fill="#fff" />
      {mood === 'confused' && <path d="M68 46 L84 50" stroke="#1f2937" strokeWidth="3" strokeLinecap="round" />}
      {/* cheeks */}
      <circle cx="32" cy="74" r="6" fill="#fb7185" opacity=".45" />
      <circle cx="88" cy="74" r="6" fill="#fb7185" opacity=".45" />
      {mouth ? (
        <path className="mouth" d={mouth} fill="none" stroke="#7c2d12" strokeWidth="4" strokeLinecap="round" />
      ) : (
        <ellipse className="mouth" cx="60" cy="80" rx="8" ry="10" fill="#7c2d12" />
      )}
    </svg>
  )
}

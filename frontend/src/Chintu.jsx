// Chintu, the tiger-cub mascot. `mood`: happy | wave | confused | wow | sleepy. `talking` moves the mouth.
// All motion is CSS (see index.css, ".chintu"), so it stays smooth and costs nothing.
export default function Chintu({ mood = 'happy', talking = false, size = 160, className = '' }) {
  const open = mood === 'wow' || talking
  return (
    <svg
      className={`chintu mood-${mood} ${talking ? 'talking' : ''} ${className}`}
      width={size} height={size * 1.05} viewBox="0 0 200 210" role="img" aria-label="Chintu the tiger cub"
    >
      <ellipse className="c-shadow" cx="100" cy="199" rx="54" ry="8" fill="rgba(70,40,110,.18)" />
      <g className="c-bob">
        {/* tail */}
        <g className="c-tail">
          <path d="M146 164 Q192 160 184 118" stroke="#FFA62B" strokeWidth="15" fill="none" strokeLinecap="round" />
          <circle cx="184" cy="116" r="9" fill="#7A3B12" />
        </g>
        {/* feet + body */}
        <ellipse cx="74" cy="186" rx="21" ry="11" fill="#FF9F1C" />
        <ellipse cx="126" cy="186" rx="21" ry="11" fill="#FF9F1C" />
        <ellipse cx="100" cy="150" rx="49" ry="44" fill="#FFB347" />
        <ellipse cx="100" cy="160" rx="30" ry="30" fill="#FFF1D6" />
        <path d="M60 122 Q100 146 140 122 L136 138 Q100 160 64 138Z" fill="#19C7B2" />
        <circle cx="82" cy="140" r="3.5" fill="#fff" opacity=".8" />
        <circle cx="100" cy="146" r="3.5" fill="#fff" opacity=".8" />
        <circle cx="118" cy="140" r="3.5" fill="#fff" opacity=".8" />
        {/* arms */}
        <g className="c-arm c-arm-l"><ellipse cx="52" cy="152" rx="12" ry="23" fill="#FFA62B" transform="rotate(18 52 152)" /></g>
        <g className="c-arm c-arm-r"><ellipse cx="148" cy="152" rx="12" ry="23" fill="#FFA62B" transform="rotate(-18 148 152)" /></g>
        {/* head */}
        <g className="c-head">
          <g className="c-ear c-ear-l"><circle cx="46" cy="56" r="21" fill="#FFB347" /><circle cx="46" cy="58" r="11" fill="#FF8FB1" /></g>
          <g className="c-ear c-ear-r"><circle cx="154" cy="56" r="21" fill="#FFB347" /><circle cx="154" cy="58" r="11" fill="#FF8FB1" /></g>
          <ellipse cx="100" cy="86" rx="63" ry="55" fill="#FFB347" />
          <g stroke="#7A3B12" strokeWidth="5" strokeLinecap="round" fill="none">
            <path d="M100 34 v15" /><path d="M82 38 l4 13" /><path d="M118 38 l-4 13" />
            <path d="M38 84 h14" /><path d="M41 98 h12" /><path d="M162 84 h-14" /><path d="M159 98 h-12" />
          </g>
          <ellipse cx="100" cy="104" rx="35" ry="25" fill="#FFF1D6" />
          <g className="c-eyes">
            <ellipse cx="74" cy="80" rx="14" ry="17" fill="#fff" />
            <ellipse cx="126" cy="80" rx="14" ry="17" fill="#fff" />
            <circle cx="76" cy="83" r="9.5" fill="#2B1A4A" /><circle cx="124" cy="83" r="9.5" fill="#2B1A4A" />
            <circle cx="79.5" cy="78" r="3.6" fill="#fff" /><circle cx="127.5" cy="78" r="3.6" fill="#fff" />
            <circle cx="72" cy="88" r="1.8" fill="#fff" /><circle cx="120" cy="88" r="1.8" fill="#fff" />
          </g>
          {mood === 'confused' && (
            <g stroke="#7A3B12" strokeWidth="4" strokeLinecap="round"><path d="M60 56 L86 62" /><path d="M114 60 L140 52" /></g>
          )}
          {mood === 'sleepy' && <path d="M60 80 Q74 90 88 80 M112 80 Q126 90 140 80" stroke="#2B1A4A" strokeWidth="4" fill="#FFB347" />}
          <path d="M91 95 Q100 90 109 95 Q100 106 91 95Z" fill="#FF6F91" />
          <circle cx="56" cy="102" r="8" fill="#FF8FB1" opacity=".55" /><circle cx="144" cy="102" r="8" fill="#FF8FB1" opacity=".55" />
          <g className="c-mouth">
            <path className="m-closed" d="M84 110 Q92 122 100 111 Q108 122 116 110" stroke="#7A3B12" strokeWidth="4.5" fill="none" strokeLinecap="round"
              style={{ opacity: open ? 0 : 1 }} />
            <g className="m-open" style={{ opacity: open ? 1 : 0 }}>
              <path d="M86 108 Q100 138 114 108 Z" fill="#7A3B12" />
              <path d="M92 120 Q100 128 108 120 Q100 114 92 120Z" fill="#FF6F91" />
            </g>
          </g>
        </g>
      </g>
    </svg>
  )
}

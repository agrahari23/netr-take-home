import { direction, ptsMagnitude } from '../../lib/format'

const GLYPH = { down: '▼', up: '▲', flat: '•' }
const WORD = { down: 'down', up: 'up', flat: 'no change' }

/**
 * A change in percentage points: "▼ 3 pts". The arrow carries the direction, so the number has no sign
 * (no "▼ −3"). Colour = status and always comes with the arrow; screen readers get the word.
 * goodWhenUp=false (a competitor's change) stays neutral ink: colour is only for OUR good/bad.
 */
export function Delta({ value, goodWhenUp = true, className = '' }) {
  if (value == null) return <span className={`text-ink-2 ${className}`}>no data</span>
  const dir = direction(value)
  const tone = !goodWhenUp || dir === 'flat' ? 'text-ink-2' : dir === 'down' ? 'text-down' : 'text-up'
  return (
    <span className={`tnum whitespace-nowrap ${tone} ${className}`}>
      <span aria-hidden="true" className="mr-1 text-[0.75em]">{GLYPH[dir]}</span>
      <span className="sr-only">{WORD[dir]} </span>
      {dir === 'flat' ? 'no change' : ptsMagnitude(value)}
    </span>
  )
}

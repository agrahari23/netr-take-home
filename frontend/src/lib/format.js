// Formatting. Shares are fractions 0..1 from the API; null means NOT measured and must never become 0.

/** Whole percentage points, with the right unit: "1 pt", "3 pts". */
export const unit = (n) => (Math.abs(n) === 1 ? 'pt' : 'pts')

export const pct = (v) => (v == null ? null : `${Math.round(v * 100)}%`)

/** Signed points for text without an arrow, e.g. "organic −12 pts", "sponsored +1 pt". */
export function pts(v) {
  if (v == null) return null
  const r = Math.round(v * 100)
  const s = r > 0 ? '+' : r < 0 ? '−' : '±'
  return `${s}${Math.abs(r)} ${unit(r)}`
}

/** Unsigned points for use next to an arrow (the arrow carries the direction): "3 pts". */
export function ptsMagnitude(v) {
  if (v == null) return null
  const r = Math.abs(Math.round(v * 100))
  return `${r} ${unit(r)}`
}

/** 'down' | 'up' | 'flat' (|change| < 1 pt is flat). */
export function direction(v) {
  if (v == null) return 'flat'
  const r = Math.round(v * 100)
  return r <= -1 ? 'down' : r >= 1 ? 'up' : 'flat'
}

/**
 * Round to whole points so the parts ADD UP to the rounded total (largest remainder; same rule as the
 * backend's apportion()). e.g. 26.09 = 24.53 + 1.56 -> 26 = 24 + 2, not 25 + 2 = 27. Works for signed changes.
 * Returns { total, parts } in whole points, or null if anything is unmeasured.
 */
export function apportion(total, parts) {
  if (total == null || parts.some((p) => p == null)) return null
  const target = Math.round(total * 100)
  const raw = parts.map((p) => p * 100)
  const out = raw.map((r) => Math.round(r))
  let diff = target - out.reduce((a, b) => a + b, 0)
  const step = Math.sign(diff)
  while (diff !== 0) {
    let best = 0
    raw.forEach((r, i) => { if ((r - out[i]) * step > (raw[best] - out[best]) * step) best = i })
    out[best] += step
    diff -= step
  }
  return { total: target, parts: out }
}

/** Split a share into organic + sponsored percentages that add up to the shown total. */
export function shareParts(share) {
  const a = apportion(share.total, [share.organic, share.sponsored])
  return a && { total: a.total, organic: a.parts[0], sponsored: a.parts[1] }
}

/** Split a change into organic + sponsored points that add up to the shown total change. */
export function deltaParts(delta) {
  const a = apportion(delta.total, [delta.organic, delta.sponsored])
  return a && { total: a.total, organic: a.parts[0], sponsored: a.parts[1] }
}

/** Signed whole points from an integer: "+20 pts", "−1 pt", "±0 pts". */
export function signedPts(n) {
  const s = n > 0 ? '+' : n < 0 ? '−' : '±'
  return `${s}${Math.abs(n)} ${unit(n)}`
}

const d = (iso) => new Date(`${iso}T00:00:00`)
export const shortDay = (iso) => d(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
export const longDay = (iso) => d(iso).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })

/** "Nov 4–10", "Nov 14", "Oct 28–Nov 3" */
export function windowText({ start, end }) {
  if (start === end) return shortDay(start)
  const a = d(start), b = d(end)
  return a.getMonth() === b.getMonth() ? `${shortDay(start)}–${b.getDate()}` : `${shortDay(start)}–${shortDay(end)}`
}

export const compact = (n) => (n >= 1000 ? `${Math.round(n / 1000)}k` : String(n))

export const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1)

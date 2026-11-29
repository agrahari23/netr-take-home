import { Fragment } from 'react'
import { deltaParts, shareParts, signedPts } from '../../lib/format'

/** "organic 24% · sponsored 2%": parts rounded so they add up to the shown total. */
export function ShareSplit({ share, className = '' }) {
  const p = shareParts(share)
  if (!p) return null
  return <span className={`text-ink-2 tnum ${className}`}>organic {p.organic}% · sponsored {p.sponsored}%</span>
}

/** "organic −12 pts · sponsored −1 pt": parts add up to the shown total change. */
export function DeltaSplit({ delta, order = ['organic', 'sponsored'], className = '' }) {
  const p = deltaParts(delta)
  if (!p) return null
  // A line may break between the parts, never inside one ("−1 / pt").
  return (
    <span className={`text-ink-2 tnum ${className}`}>
      {order.map((k, i) => (
        <Fragment key={k}>
          {i > 0 && ' '}
          <span className="whitespace-nowrap">{i > 0 && '· '}{k} {signedPts(p[k])}</span>
        </Fragment>
      ))}
    </span>
  )
}

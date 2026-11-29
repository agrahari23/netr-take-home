import { Badge, Delta, DeltaSplit, ShareValue } from '../../components/ui'
import { deltaParts, pct, shortDay, unit, windowText } from '../../lib/format'

/** "31% → 18%" with each side's window underneath, so every number says which days it covers. */
export function BeforeSince({ before, since, beforeWindow, sinceWindow }) {
  return (
    <span className="tnum">
      <span className="whitespace-nowrap">
        <ShareValue value={before.total} format={pct} /> → <ShareValue value={since.total} format={pct} />
      </span>
      {beforeWindow && sinceWindow && (
        <span className="block text-xs text-ink-2">
          <span className="whitespace-nowrap">{windowText(beforeWindow)} avg</span>{' '}
          <span className="whitespace-nowrap">→ {windowText(sinceWindow)} avg</span>
        </span>
      )}
    </span>
  )
}

/** Our change: arrow + points, with organic/sponsored parts that add up to it. */
export function Change({ delta }) {
  return (
    <>
      <Delta value={delta.total} />
      <DeltaSplit delta={delta} className="block text-xs" />
    </>
  )
}

/** A competitor's change: neutral ink (colour is reserved for our own status); parts add up. */
export function Gainer({ gainer }) {
  if (!gainer) return <span className="text-ink-2">–</span>
  const p = deltaParts(gainer.delta)
  return (
    <span>
      <span className="whitespace-nowrap">
        <b>{gainer.brand}</b>{' '}
        {p && <span className="tnum">+{p.total} {unit(p.total)}</span>}
      </span>
      <DeltaSplit delta={gainer.delta} order={['sponsored', 'organic']} className="block text-xs" />
    </span>
  )
}

export function StockCell({ hits }) {
  if (!hits.length) return <span className="text-ink-2">in stock</span>
  const stores = new Set(hits.map((h) => h.store_id)).size
  return <Badge kind="stock" caps={false} className="whitespace-nowrap">Out at {stores} store{stores > 1 ? 's' : ''}</Badge>
}

export function Since({ day }) {
  return <span className="whitespace-nowrap text-ink-2">since {shortDay(day)}</span>
}

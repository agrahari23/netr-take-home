import { ShareSplit } from '../../components/ui'
import { pct, shortDay } from '../../lib/format'

/** One tooltip for every series at the hovered day. Values lead; names follow; line keys, not boxes. */
export function ChartTooltip({ active, payload, label, series, names }) {
  if (!active || !payload?.length) return null
  const row = payload[0].payload
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-2 text-sm shadow-lg">
      <p className="mb-1 text-xs text-ink-2">{shortDay(label)}</p>
      {series.map((s) => (
        <p key={s.key} className="flex flex-wrap items-center gap-x-2">
          <span className="inline-block h-0.5 w-3" style={{ background: s.color }} aria-hidden="true" />
          <b className="tnum">{pct(row[s.key]) ?? 'no data'}</b>
          <span className="text-ink-2">{names[s.key]}</span>
          <ShareSplit share={{ total: row[s.key], organic: row[s.organic], sponsored: row[s.sponsored] }} className="text-xs" />
        </p>
      ))}
    </div>
  )
}

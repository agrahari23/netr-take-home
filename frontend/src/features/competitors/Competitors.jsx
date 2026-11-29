import { Card, Delta, ShareValue } from '../../components/ui'
import { useDashboardData } from '../../hooks/useDashboard'
import { pct, windowText } from '../../lib/format'

function BrandBar({ row, max, ours }) {
  const width = ((row.current.total ?? 0) / max) * 100
  return (
    <li className="grid grid-cols-[1fr_auto_4.5rem] items-center gap-x-2 gap-y-1 text-sm sm:grid-cols-[6rem_1fr_3rem_4.5rem]">
      <span className={ours ? 'font-semibold' : ''}>{row.brand}</span>
      {/* Phones: the bar gets its own full-width line, or there would be no room to compare lengths. */}
      <span className="order-last col-span-3 h-3 rounded-r sm:order-none sm:col-span-1" aria-hidden="true"
            style={{ width: `${width}%`, background: ours ? 'var(--ink)' : 'var(--series-2)' }} />
      <span className="text-right tnum"><ShareValue value={row.current.total} format={pct} /></span>
      {/* Only our own change is coloured; a competitor's change is neutral. */}
      <Delta value={row.delta.total} goodWhenUp={ours} className="text-right text-xs" />
    </li>
  )
}

/** 6. Who holds the shelf: every brand, on the SAME comparison as the tiles (latest day vs the tiles' baseline). */
export function Competitors() {
  const { competitors, meta, summary } = useDashboardData()
  const rows = [...competitors.brands].sort((a, b) => (b.current.total ?? 0) - (a.current.total ?? 0))
  const max = Math.max(...rows.map((r) => r.current.total ?? 0), 0.01)
  return (
    <Card title="Who holds the shelf"
          subtitle={`First-screen share (top 8) on ${windowText(competitors.current)}, all keywords and cities. `
                    + `Change vs ${summary.baseline_label}, same as the tiles.`}>
      <ul className="space-y-2">
        {rows.map((r) => <BrandBar key={r.brand} row={r} max={max} ours={r.brand === meta.brand} />)}
      </ul>
    </Card>
  )
}

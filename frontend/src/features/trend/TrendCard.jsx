import { useState } from 'react'
import { Card } from '../../components/ui'
import { useDashboardData } from '../../hooks/useDashboard'
import { useSelection } from '../../hooks/useSelection'
import { useTrendComparison } from '../../hooks/useTrendComparison'
import { cap } from '../../lib/format'
import { SERIES } from './series'
import { TrendLines } from './TrendLines'
import { TrendTable } from './TrendTable'

function Legend({ series, names }) {
  return (
    <div className="mb-2 flex flex-wrap gap-4 text-sm text-ink-2" aria-label="legend">
      {series.map((s) => (
        <span key={s.key} className="inline-flex items-center gap-1.5">
          <span className="inline-block h-0.5 w-4" style={{ background: s.color }} aria-hidden="true" />{names[s.key]}
        </span>
      ))}
    </div>
  )
}

/** 4. Evidence for the selected loss: our daily share vs the competitor that gained. No selection = overall. */
export function TrendCard() {
  const { meta } = useDashboardData()
  const { selectedLoss: loss } = useSelection()
  const [asTable, setAsTable] = useState(false)
  const competitor = loss?.gainer?.brand ?? null
  const { status, data: rows, error } = useTrendComparison({
    brand: meta.brand, competitor, keyword: loss?.keyword, city: loss?.city,
  })

  const names = { us: meta.brand, them: competitor }
  const series = SERIES.filter((s) => names[s.key])
  const gaps = rows?.filter((r) => r.us == null).length ?? 0
  const title = loss ? `${cap(loss.keyword)} · ${loss.city}` : 'All keywords · all cities'

  return (
    <Card title={title} subtitle="First-screen share (top 8), daily"
          action={<button type="button" className="text-sm text-ink-2 underline" onClick={() => setAsTable((t) => !t)}>
            {asTable ? 'show chart' : 'show as table'}</button>}>
      {series.length > 1 && <Legend series={series} names={names} />}
      {status === 'loading' && <div className="h-56 animate-pulse rounded bg-wash sm:h-64" />}
      {status === 'error' && <p className="text-sm text-down">⊘ {error.message}</p>}
      {status === 'success' && (asTable
        ? <TrendTable rows={rows} series={series} names={names} />
        : <TrendLines rows={rows} series={series} names={names} since={loss?.since} />)}
      <p className="mt-2 text-xs text-ink-2">
        {gaps > 0 && `${gaps} day(s) not measured: shown as a gap, not zero. `}
        Organic/sponsored split in the tooltip.
      </p>
    </Card>
  )
}

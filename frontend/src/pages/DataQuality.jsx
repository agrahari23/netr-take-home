import { Badge } from '../components/ui'
import { CoverageTable } from '../features/data-quality/CoverageTable'
import { RawChecks } from '../features/data-quality/RawChecks'
import { DataNotes } from '../features/data-notes/DataNotes'
import { useDashboardData } from '../hooks/useDashboard'
import { routeHref } from '../hooks/useHashRoute'

const VERDICT = { trusted: 'up', trusted_with_gaps: 'warn', untrusted: 'down' }

/** Everything about the data itself: plain notes, coverage per day, and the raw check output. */
export function DataQuality() {
  const { quality } = useDashboardData()
  return (
    <>
      <a href={routeHref('dashboard')} className="text-sm text-ink-2 underline">← Back to the dashboard</a>
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h1 className="text-xl font-semibold">Data quality</h1>
        <Badge kind={VERDICT[quality.verdict] ?? 'neutral'}>{(quality.verdict ?? 'not checked').replaceAll('_', ' ')}</Badge>
        {quality.checked_at && <span className="text-sm text-ink-2">checked {quality.checked_at.replace('T', ' ').slice(0, 16)} UTC</span>}
      </header>
      <DataNotes detailsLink={false} />
      <CoverageTable days={quality.coverage_by_day} storesTotal={quality.stores_total} />
      <RawChecks checks={quality.checks} />
    </>
  )
}

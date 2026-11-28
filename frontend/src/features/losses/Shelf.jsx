import { useDashboardData } from '../../hooks/useDashboard'
import { useSerp } from '../../hooks/useSerp'
import { shortDay } from '../../lib/format'

const FIRST_SCREEN = 8

/** What one shopper actually saw: the quickest way to believe (or doubt) a number. */
export function Shelf({ storeId, storeName, keyword, day, onClose }) {
  const { meta } = useDashboardData()
  const { status, data, error } = useSerp({ storeId, keyword, day })
  return (
    <div className="mt-2 rounded-lg border border-line bg-plane p-3">
      <div className="mb-2 flex items-baseline justify-between gap-2">
        <p className="text-sm font-semibold">What a shopper at {storeName} saw for “{keyword}” on {shortDay(day)}</p>
        <button type="button" onClick={onClose} className="shrink-0 text-sm text-ink-2 underline">close</button>
      </div>
      {status === 'loading' && <p className="text-sm text-ink-2">Loading…</p>}
      {status === 'error' && <p className="text-sm text-down">⊘ {error.message}</p>}
      {status === 'success' && (
        <ol className="space-y-1 text-sm">
          {data.results.filter((r) => r.position <= FIRST_SCREEN).map((r) => (
            <li key={r.position} className={`flex gap-2 ${r.brand === meta.brand ? 'font-semibold' : 'text-ink-2'}`}>
              <span className="w-5 shrink-0 text-right tnum">{r.position}</span>
              <span className="min-w-0 flex-1 truncate">{r.title}</span>
              {r.sponsored && <span className="shrink-0 rounded border border-axis px-1 text-[10px] uppercase">ad</span>}
              {!r.in_stock && <span className="shrink-0 text-down">⊘ out</span>}
            </li>
          ))}
          {data.status === 'partial' && <li className="text-xs text-warn">◐ only page 1 collected (positions 9+ not measured)</li>}
        </ol>
      )}
    </div>
  )
}

import { useMemo } from 'react'
import {
  fetchCompetitors, fetchLosses, fetchMeta, fetchOutages, fetchQuality, fetchSummary, fetchTrend,
} from '../api/endpoints'
import { useAsync } from '../hooks/useAsync'
import { DashboardContext } from './contexts'

/**
 * Everything the page shows on first paint. Independent calls run in parallel; then the calls that need
 * the summary's comparison run with it, so every section compares the SAME two windows as the tiles.
 */
async function loadDashboard(signal) {
  const opts = { signal }
  const [meta, summary, losses, outages, quality] = await Promise.all([
    fetchMeta(opts), fetchSummary(opts), fetchLosses(opts), fetchOutages(opts), fetchQuality(opts),
  ])
  const comparison = { current: { start: summary.day, end: summary.day }, baseline: summary.baseline_window }
  const [competitors, overallTrend] = await Promise.all([
    fetchCompetitors(comparison, opts),
    fetchTrend({ brand: meta.brand }, opts),
  ])
  return { meta, summary, losses, outages, quality, competitors, overallTrend }
}

export function DashboardProvider({ children }) {
  const { status, data, error, reload } = useAsync(loadDashboard, [])
  const value = useMemo(() => ({ status, data, error, reload }), [status, data, error, reload])
  return <DashboardContext.Provider value={value}>{children}</DashboardContext.Provider>
}

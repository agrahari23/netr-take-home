import { fetchTrend } from '../api/endpoints'
import { useAsync } from './useAsync'

/**
 * Daily first-screen share for our brand and (optionally) one competitor, over the same scope,
 * merged into one row per day for charting. Unmeasured days stay null (a gap), never 0.
 */
export function useTrendComparison({ brand, competitor, keyword, city }) {
  return useAsync(async (signal) => {
    const scope = { keyword, city }
    const [us, them] = await Promise.all([
      fetchTrend({ brand, ...scope }, { signal }),
      competitor ? fetchTrend({ brand: competitor, ...scope }, { signal }) : null,
    ])
    const theirs = new Map((them?.points ?? []).map((p) => [p.day, p.share]))
    return us.points.map((p) => {
      const t = theirs.get(p.day)
      return {
        day: p.day,
        us: p.share.total, usOrganic: p.share.organic, usSponsored: p.share.sponsored,
        them: t?.total ?? null, themOrganic: t?.organic ?? null, themSponsored: t?.sponsored ?? null,
        measured: p.share.coverage.searches_measured,
        expected: p.share.coverage.searches_expected,
      }
    })
  }, [brand, competitor, keyword, city], { enabled: Boolean(brand) })
}

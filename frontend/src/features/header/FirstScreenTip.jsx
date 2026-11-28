import { InfoTip } from '../../components/ui'
import { useDashboardData } from '../../hooks/useDashboard'

/** Explains the metric in plain words. The name comes from /api/meta so the page can't drift from the backend. */
export function FirstScreenTip() {
  const { meta } = useDashboardData()
  return (
    <InfoTip label="first-screen share">
      <strong className="block">{meta.metric_name}</strong>
      <span className="mt-1 block">
        Of the first 8 products a shopper sees after searching, how many are ours. Big searches count more
        (weighted by monthly searches). Positions 9 and below aren't counted.
      </span>
      <span className="mt-2 block text-ink-2">
        <b className="text-ink">Organic</b> = slots earned by ranking. <b className="text-ink">Sponsored</b> = ad slots.
        Organic + sponsored = total.
      </span>
    </InfoTip>
  )
}

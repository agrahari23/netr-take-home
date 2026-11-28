import { Badge } from '../../components/ui'
import { useDashboardData } from '../../hooks/useDashboard'

// headline_kind -> presentation. Wording itself comes from the backend, so the page and ask-box agree.
const KINDS = {
  problem: { badge: 'down', label: 'Needs attention', bar: 'border-l-down' },
  watch: { badge: 'warn', label: 'Watch', bar: 'border-l-warn' },
  stable: { badge: 'up', label: 'All stable', bar: 'border-l-up' },
  untrusted: { badge: 'down', label: "Don't act on these numbers", bar: 'border-l-down' },
  no_data: { badge: 'neutral', label: 'No data', bar: 'border-l-axis' },
}

/** 1. The one message. */
export function Headline() {
  const { summary } = useDashboardData()
  const k = KINDS[summary.headline_kind] ?? KINDS.no_data
  return (
    <section className={`rounded-xl border border-l-4 border-line ${k.bar} bg-surface p-5 sm:p-7`}>
      <Badge kind={k.badge}>{k.label}</Badge>
      <p className="mt-2 text-lg font-medium leading-snug sm:text-xl">{summary.headline}</p>
    </section>
  )
}

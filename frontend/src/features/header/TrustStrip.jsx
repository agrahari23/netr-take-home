import { Badge } from '../../components/ui'
import { useDashboardData } from '../../hooks/useDashboard'
import { longDay } from '../../lib/format'

const VERDICT = {
  trusted: { kind: 'up', text: 'Data trusted' },
  trusted_with_gaps: { kind: 'warn', text: 'Trusted, with gaps' },
  untrusted: { kind: 'down', text: 'Data checks failed' },
}
const UNCHECKED = { kind: 'neutral', text: 'Not checked' }

/** 0. One thin line: which day the data is for, whether to trust it, and the gaps in a few words. */
export function TrustStrip() {
  const { meta, summary, quality } = useDashboardData()
  const verdict = VERDICT[quality.verdict] ?? UNCHECKED
  const gaps = quality.notes.map((n) => n.short).filter(Boolean).join(' · ')
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
      <span className="font-semibold">{meta.brand}</span>
      <span className="text-ink-2">data for {longDay(summary.day)}</span>
      <a href="#data-notes"><Badge kind={verdict.kind}>{verdict.text}</Badge></a>
      {gaps && <span className="w-full text-ink-2 sm:w-auto">{gaps}</span>}
    </div>
  )
}

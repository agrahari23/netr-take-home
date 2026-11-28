import { Badge, Card } from '../../components/ui'
import { useDashboardData } from '../../hooks/useDashboard'
import { routeHref } from '../../hooks/useHashRoute'

// note.kind -> badge. Plain words come from the backend (/api/quality notes).
const KIND = {
  untrusted: { kind: 'down', label: 'Failed' },
  missing: { kind: 'down', label: 'Gap' },
  partial: { kind: 'warn', label: 'Partial' },
  duplicate: { kind: 'neutral', label: 'Merged' },
  not_available: { kind: 'neutral', label: 'N/A' },
}

/** 7. What was and wasn't measured, in one line each. Raw check output lives on the data quality page. */
export function DataNotes({ detailsLink = true }) {
  const { quality } = useDashboardData()
  return (
    <Card id="data-notes" title="Data notes"
          action={detailsLink && <a href={routeHref('quality')} className="text-sm text-ink-2 underline">Data quality details →</a>}>
      <ul className="space-y-2 text-sm">
        {quality.notes.map((n, i) => {
          const k = KIND[n.kind] ?? KIND.not_available
          return (
            <li key={`${n.kind}-${n.day ?? i}`} className="grid grid-cols-[4.5rem_1fr] gap-2">
              <Badge kind={k.kind}>{k.label}</Badge>
              <span>{n.text}</span>
            </li>
          )
        })}
      </ul>
    </Card>
  )
}

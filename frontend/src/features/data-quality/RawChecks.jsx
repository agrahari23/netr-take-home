import { Badge, Card } from '../../components/ui'

const STATUS = { pass: 'up', warn: 'warn', fail: 'down' }

/** The checks step's output, as recorded (for whoever runs the pipeline, not the brand manager). */
export function RawChecks({ checks }) {
  return (
    <Card title="Check output" subtitle="As recorded by the checks step (python -m app.checks_service.checks).">
      <ul className="divide-y divide-line text-sm">
        {checks.map((c, i) => (
          <li key={`${c.check_name}-${c.scope ?? ''}-${i}`} className="flex flex-wrap gap-x-3 gap-y-0.5 py-2">
            <Badge kind={STATUS[c.status]}>{c.status}</Badge>
            <span className="font-mono text-xs leading-5">{c.check_name}</span>
            {c.scope && <span className="font-mono text-xs leading-5 text-ink-2">{c.scope}</span>}
            <span className="w-full text-ink-2">{c.detail}</span>
          </li>
        ))}
      </ul>
    </Card>
  )
}

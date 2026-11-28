import { Card } from '../../components/ui'
import { shortDay } from '../../lib/format'

const COLS = [
  { key: 'complete', label: 'Complete', tone: () => '' },
  { key: 'partial', label: 'Top 8 only', tone: (v) => (v ? 'text-warn' : '') },
  { key: 'empty', label: 'No results', tone: () => '' },
  { key: 'missing', label: 'Not measured', tone: (v) => (v ? 'text-down' : '') },
]

/** Searches per day by coverage status (canonical stores only). */
export function CoverageTable({ days, storesTotal }) {
  return (
    <Card title="Coverage by day" subtitle={`Searches per day across ${storesTotal} stores, by what was collected.`}>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[28rem] text-sm tnum">
          <thead>
            <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-ink-2">
              <th className="py-2 pr-3 font-medium">Day</th>
              {COLS.map((c) => <th key={c.key} className="py-2 pr-3 text-right font-medium">{c.label}</th>)}
            </tr>
          </thead>
          <tbody>
            {days.map((d) => {
              const row = { ...d, missing: d.failed + d.pending }
              return (
                <tr key={d.day} className="border-b border-line">
                  <td className="py-1.5 pr-3">{shortDay(d.day)}</td>
                  {COLS.map((c) => <td key={c.key} className={`py-1.5 pr-3 text-right ${c.tone(row[c.key])}`}>{row[c.key]}</td>)}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

import { ShareValue } from '../../components/ui'
import { pct, shortDay } from '../../lib/format'

/** The chart's data as a table: every value reachable without hovering. */
export function TrendTable({ rows, series, names }) {
  return (
    <div className="max-h-64 overflow-auto">
      <table className="w-full text-sm tnum">
        <thead>
          <tr className="text-left text-xs uppercase text-ink-2">
            <th className="py-1 pr-2 font-medium">Day</th>
            {series.map((s) => <th key={s.key} className="py-1 pr-2 font-medium">{names[s.key]}</th>)}
            <th className="py-1 font-medium">Measured</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.day} className="border-t border-line">
              <td className="py-1 pr-2">{shortDay(r.day)}</td>
              {series.map((s) => <td key={s.key} className="py-1 pr-2"><ShareValue value={r[s.key]} format={pct} /></td>)}
              <td className="py-1 text-ink-2">{r.measured}/{r.expected} searches</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

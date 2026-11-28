import { NoData } from '../../components/ui'

/** label · value (+ the day it's for) · detail lines. A null value renders "no data", never 0. */
export function StatTile({ label, tip, value, when, children }) {
  return (
    <div className="rounded-xl border border-line bg-surface p-5 sm:p-6">
      <div className="flex items-center text-sm text-ink-2">{label}{tip}</div>
      <div className="mt-1 flex items-baseline gap-2">
        <span className="text-3xl font-semibold">{value ?? <NoData />}</span>
        {when && <span className="text-sm text-ink-2">on {when}</span>}
      </div>
      {children}
    </div>
  )
}

import { Delta, DeltaSplit } from '../../components/ui'
import { cap, compact } from '../../lib/format'
import { lossKey } from '../../lib/keys'
import { BeforeSince, Gainer, Since, StockCell } from './cells'
import { StoreDetail } from './StoreDetail'

/** Phone and tablet layout (below xl): one card per loss, same content as the table. */
export function LossCards({ rows, day, selectedKey, onSelect, expandedKey, onToggle }) {
  return (
    <div className="space-y-3 xl:hidden">
      {rows.map((l) => {
        const k = lossKey(l)
        return (
          <article key={k} onClick={() => onSelect(k)}
                   className={`rounded-lg border p-3 ${selectedKey === k ? 'border-ink' : 'border-line'}`}>
            <div className="flex items-baseline justify-between gap-2">
              <h3 className="font-semibold">{cap(l.keyword)} · {l.city}</h3>
              <span className="text-xs text-ink-2">{compact(l.monthly_searches)}/mo</span>
            </div>
            <div className="mt-1 text-sm">
              <BeforeSince before={l.before} since={l.since_share} beforeWindow={l.before_window} sinceWindow={l.since_window} />
            </div>
            <p className="mt-1 text-sm"><Delta value={l.delta.total} /> <Since day={l.since} /></p>
            <DeltaSplit delta={l.delta} className="block text-xs" />
            <div className="mt-2 grid gap-2 text-sm sm:grid-cols-2">
              <div><p className="text-xs text-ink-2">Stock</p><StockCell hits={l.stock} /></div>
              <div><p className="text-xs text-ink-2">Who gained</p><Gainer gainer={l.gainer} /></div>
            </div>
            <button type="button" className="mt-2 py-1 text-sm text-ink-2 underline"
                    onClick={(e) => { e.stopPropagation(); onToggle(k) }}>
              {expandedKey === k ? 'hide stores' : `${l.stores.length} stores`}
            </button>
            {expandedKey === k && (
              <div className="mt-2" onClick={(e) => e.stopPropagation()}><StoreDetail loss={l} day={day} /></div>
            )}
          </article>
        )
      })}
    </div>
  )
}

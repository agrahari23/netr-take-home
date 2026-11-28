import { useState } from 'react'
import { Delta } from '../../components/ui'
import { shortDay } from '../../lib/format'
import { BeforeSince } from './cells'
import { Shelf } from './Shelf'

/** Per-store breakdown of one keyword x city loss, each with a "see the shelf" drill-down. */
export function StoreDetail({ loss, day }) {
  const [shelfStore, setShelfStore] = useState(null)
  const toggle = (id) => setShelfStore((cur) => (cur === id ? null : id))
  return (
    <div className="space-y-1">
      <p className="text-xs uppercase tracking-wide text-ink-2">By store · before → since {shortDay(loss.since)}</p>
      {loss.stores.map((s) => (
        <div key={s.store_id}>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-sm">
            <span className="w-28 font-medium">{s.store_name}</span>
            <BeforeSince before={s.before} since={s.since} />
            <Delta value={s.delta.total} />
            {s.out_of_stock.length > 0 && <span className="text-down">⊘ {s.out_of_stock.join(', ')} out</span>}
            <button type="button" className="ml-auto text-ink-2 underline" onClick={() => toggle(s.store_id)}>
              {shelfStore === s.store_id ? 'hide shelf' : 'see the shelf'}
            </button>
          </div>
          {shelfStore === s.store_id && (
            <Shelf storeId={s.store_id} storeName={s.store_name} keyword={loss.keyword} day={day} onClose={() => setShelfStore(null)} />
          )}
        </div>
      ))}
    </div>
  )
}

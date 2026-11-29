import { Fragment } from 'react'
import { cap, compact } from '../../lib/format'
import { lossKey } from '../../lib/keys'
import { BeforeSince, Change, Gainer, Since, StockCell } from './cells'
import { StoreDetail } from './StoreDetail'

const COLUMNS = ['Keyword · city', 'Searches/mo', 'Before → since', 'Change', 'Stock', 'Who gained', '']

/** Desktop layout (xl and up: seven columns need the room). Row click selects it for the chart; "stores" expands per-store detail. */
export function LossTable({ rows, day, selectedKey, onSelect, expandedKey, onToggle }) {
  return (
    <table className="hidden w-full text-sm xl:table">
      <thead>
        <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-ink-2">
          {COLUMNS.map((c, i) => <th key={c || i} className={`py-2 pr-3 font-medium ${i === 1 ? 'text-right' : ''}`}>{c}</th>)}
        </tr>
      </thead>
      <tbody>
        {rows.map((l) => {
          const k = lossKey(l)
          return (
            <Fragment key={k}>
              <tr onClick={() => onSelect(k)} aria-selected={selectedKey === k}
                  className={`cursor-pointer border-b border-line align-top hover:bg-wash ${selectedKey === k ? 'bg-wash' : ''}`}>
                <td className="py-2.5 pr-3 font-semibold whitespace-nowrap">{cap(l.keyword)}
                  <span className="block text-xs font-normal">{l.city} · <Since day={l.since} /></span></td>
                <td className="py-2.5 pr-3 text-right tnum">{compact(l.monthly_searches)}</td>
                <td className="py-2.5 pr-3"><BeforeSince before={l.before} since={l.since_share} beforeWindow={l.before_window} sinceWindow={l.since_window} /></td>
                <td className="py-2.5 pr-3"><Change delta={l.delta} /></td>
                <td className="py-2.5 pr-3"><StockCell hits={l.stock} /></td>
                <td className="py-2.5 pr-3"><Gainer gainer={l.gainer} /></td>
                <td className="py-2.5 text-right">
                  <button type="button" className="text-ink-2 underline" onClick={(e) => { e.stopPropagation(); onToggle(k) }}>
                    {expandedKey === k ? 'hide' : 'stores'}
                  </button>
                </td>
              </tr>
              {expandedKey === k && (
                <tr className="border-b border-line bg-plane"><td colSpan={COLUMNS.length} className="p-3"><StoreDetail loss={l} day={day} /></td></tr>
              )}
            </Fragment>
          )
        })}
      </tbody>
    </table>
  )
}

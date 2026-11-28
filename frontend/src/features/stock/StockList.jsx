import { Badge, Card } from '../../components/ui'
import { useDashboardData } from '../../hooks/useDashboard'
import { shortDay } from '../../lib/format'

function OutageRow({ outage: o }) {
  return (
    <li className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5 py-2 text-sm">
      {o.ongoing ? <Badge kind="stock">Out now</Badge> : <Badge>Ended {shortDay(o.end)}</Badge>}
      <span className="font-medium">{o.title}</span>
      <span className="text-ink-2">{o.store_name} · {o.city}</span>
      <span className="w-full text-ink-2 tnum sm:ml-auto sm:w-auto">
        since {shortDay(o.start)} · {o.days} days · on the first screen {o.first_screen_hits}× while out
      </span>
    </li>
  )
}

/** 5. Stock outages, by the agreed rule (see README "Outage rule"). */
export function StockList() {
  const { outages } = useDashboardData()
  return (
    <Card title="Out of stock"
          subtitle={`Out at a store = ≥${outages.min_days} days with every sighting out, and ≥${outages.min_sightings} sightings in total.`}>
      {outages.outages.length === 0
        ? <p className="text-sm text-ink-2">No sustained outages.</p>
        : <ul className="divide-y divide-line">
            {outages.outages.map((o) => <OutageRow key={`${o.product_id}|${o.store_id}|${o.start}`} outage={o} />)}
          </ul>}
    </Card>
  )
}

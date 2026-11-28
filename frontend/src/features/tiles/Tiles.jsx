import { Delta, InfoTip, ShareSplit } from '../../components/ui'
import { useDashboardData } from '../../hooks/useDashboard'
import { pct, shortDay } from '../../lib/format'
import { FirstScreenTip } from '../header/FirstScreenTip'
import { Sparkline } from './Sparkline'
import { StatTile } from './StatTile'

const diff = (a, b) => (a != null && b != null ? a - b : null)

/** Every tile states its window: the value is for `day`, the change is vs the summary's baseline. */
function VsBaseline({ value }) {
  const { summary } = useDashboardData()
  return (
    <p className="mt-1 text-sm">
      <Delta value={value} /><span className="text-ink-2"> vs {summary.baseline_label}</span>
    </p>
  )
}

function ShareTile() {
  const { summary, overallTrend } = useDashboardData()
  const y = summary.yesterday
  const days = overallTrend.points
  return (
    <StatTile label="First-screen share (top 8)" tip={<FirstScreenTip />} value={pct(y.total)} when={shortDay(summary.day)}>
      <VsBaseline value={summary.delta.total} />
      <ShareSplit share={y} className="mt-1 block text-sm" />
      <Sparkline values={days.map((p) => p.share.total)} />
      <p className="text-xs text-ink-2">{shortDay(days[0].day)}–{shortDay(days[days.length - 1].day)}, daily</p>
    </StatTile>
  )
}

function SellableTile() {
  const { summary } = useDashboardData()
  return (
    <StatTile label="Sellable share (top 8, in stock)" value={pct(summary.yesterday.in_stock)} when={shortDay(summary.day)}
              tip={<InfoTip label="sellable share">
                First-screen share (top 8), counting only slots where our product was <b>in stock</b> at that store.
                A slot shown as out of stock can't be bought, so this is the visibility that can turn into sales.
              </InfoTip>}>
      <VsBaseline value={diff(summary.yesterday.in_stock, summary.baseline.in_stock)} />
      <p className="mt-1 text-sm text-ink-2">visibility that can actually sell</p>
    </StatTile>
  )
}

function OutOfStockTile() {
  const { outages, summary } = useDashboardData()
  const ongoing = outages.outages.filter((o) => o.ongoing)
  const products = new Set(ongoing.map((o) => o.product_id)).size
  const stores = new Set(ongoing.map((o) => o.store_id)).size
  const since = ongoing.map((o) => o.start).sort()[0]
  return (
    <StatTile label="Out of stock now" when={shortDay(summary.day)}
              value={ongoing.length ? `${products} product${products > 1 ? 's' : ''}` : 'None'}>
      <p className="mt-1 text-sm">
        {ongoing.length
          ? <span className="text-down">⊘ at {stores} store{stores > 1 ? 's' : ''}, since {shortDay(since)}</span>
          : <span className="text-ink-2">no sustained outages</span>}
      </p>
      <p className="mt-1 text-sm text-ink-2">≥{outages.min_days} days and ≥{outages.min_sightings} sightings, all out</p>
    </StatTile>
  )
}

/** 2. Three numbers, all for the latest day, all compared against the same baseline. */
export function Tiles() {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
      <ShareTile />
      <SellableTile />
      <OutOfStockTile />
    </div>
  )
}

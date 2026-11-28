import { SelectionProvider } from '../contexts/SelectionProvider'
import { Competitors } from '../features/competitors/Competitors'
import { DataNotes } from '../features/data-notes/DataNotes'
import { Headline } from '../features/header/Headline'
import { TrustStrip } from '../features/header/TrustStrip'
import { LossesCard } from '../features/losses/LossesCard'
import { StockList } from '../features/stock/StockList'
import { Tiles } from '../features/tiles/Tiles'
import { TrendCard } from '../features/trend/TrendCard'
import { useDashboardData } from '../hooks/useDashboard'

/** Sections in reading order: trust -> one message -> numbers -> where/why -> evidence -> detail. */
export function Dashboard() {
  const { summary, meta } = useDashboardData()
  return (
    <>
      <TrustStrip />
      <Headline />
      {/* If the checks failed, don't present numbers as fact: show only what's wrong with the data. */}
      {summary.headline_kind === 'untrusted' ? <DataNotes /> : (
        <SelectionProvider>
          <Tiles />
          <LossesCard />
          <TrendCard />
          <StockList />
          <Competitors />
          <DataNotes />
          <footer className="pb-6 pt-2 text-xs text-ink-2">{meta.metric_name}: {meta.metric_definition}</footer>
        </SelectionProvider>
      )}
    </>
  )
}

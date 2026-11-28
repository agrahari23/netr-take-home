import { useState } from 'react'
import { Card } from '../../components/ui'
import { useDashboardData } from '../../hooks/useDashboard'
import { useSelection } from '../../hooks/useSelection'
import { LossCards } from './LossCards'
import { LossTable } from './LossTable'

/** The pairs not listed: stable ones, and ones where the platform returns nothing (not "stable"). */
function OtherPairs({ losses }) {
  const none = losses.no_results_pairs
  return (
    <p className="mt-3 text-sm text-ink-2">
      {losses.stable_pairs} other keyword × city pair{losses.stable_pairs === 1 ? '' : 's'} stable
      {none.length > 0 && <> · {none.length} with no results ({none.map((p) => `${p.keyword} in ${p.city}`).join(', ')})</>}.
    </p>
  )
}

/** 3. Where we lost ground, keyword x city. Owns the expand state; selection lives in SelectionContext. */
export function LossesCard() {
  const { losses } = useDashboardData()
  const { selectedKey, select } = useSelection()
  const [expandedKey, setExpandedKey] = useState(null)
  const onToggle = (k) => setExpandedKey((cur) => (cur === k ? null : k))
  const rows = losses.losses
  const props = { rows, day: losses.latest_day, selectedKey, onSelect: select, expandedKey, onToggle }

  return (
    <Card title="Where we lost ground"
          subtitle="Sustained drops in first-screen share (top 8), by keyword × city. Biggest search-volume loss first.">
      {rows.length === 0 ? (
        <><p className="text-sm text-ink-2">No sustained drops.</p><OtherPairs losses={losses} /></>
      ) : (
        <>
          <LossCards {...props} />
          <LossTable {...props} />
          <OtherPairs losses={losses} />
        </>
      )}
    </Card>
  )
}

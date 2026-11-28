import { useMemo, useState } from 'react'
import { useDashboardData } from '../hooks/useDashboard'
import { lossKey } from '../lib/keys'
import { SelectionContext } from './contexts'

/** Which "where we lost ground" row is selected; drives the evidence chart. Defaults to the biggest loss. */
export function SelectionProvider({ children }) {
  const { losses } = useDashboardData()
  const [picked, setPicked] = useState(null)
  const value = useMemo(() => {
    const rows = losses.losses
    const selectedKey = picked ?? (rows[0] ? lossKey(rows[0]) : null)
    return {
      selectedKey,
      selectedLoss: rows.find((l) => lossKey(l) === selectedKey) ?? null,
      select: setPicked,
    }
  }, [losses, picked])
  return <SelectionContext.Provider value={value}>{children}</SelectionContext.Provider>
}

import { useContext } from 'react'
import { SelectionContext } from '../contexts/contexts'

/** { selectedKey, selectedLoss, select } */
export function useSelection() {
  const ctx = useContext(SelectionContext)
  if (!ctx) throw new Error('useSelection must be used inside <SelectionProvider>')
  return ctx
}

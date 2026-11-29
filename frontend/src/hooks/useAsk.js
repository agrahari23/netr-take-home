import { useContext } from 'react'
import { AskContext } from '../contexts/contexts'

/** The ask-box chat: { messages, pending, ask, stop, retry, reset }. */
export function useAsk() {
  const ctx = useContext(AskContext)
  if (!ctx) throw new Error('useAsk must be used inside <AskProvider>')
  return ctx
}

import { useCallback, useEffect, useMemo, useReducer, useRef } from 'react'
import { askQuestion, resetChat } from '../api/endpoints'
import { askErrorText } from '../lib/askError'
import { AskContext } from './contexts'
import { askReducer, initialChat } from './askReducer'

// Longer than the server can take (75s limit + one last 20s model call), so its own message arrives first.
const TIMEOUT_MS = 110_000

/**
 * One chat, kept in memory only: refreshing the page or pressing "New chat" starts again.
 * One question at a time. A reply is ignored if its request was stopped or the chat was reset.
 */
export function AskProvider({ children }) {
  const [state, dispatch] = useReducer(askReducer, initialChat)
  const request = useRef(null)    // AbortController for the question being answered
  const nextId = useRef(0)
  const { messages, pending, sessionId } = state

  useEffect(() => () => request.current?.abort(), [])

  const send = useCallback(async (question, retryOf) => {
    if (request.current) return
    const ctrl = new AbortController()
    request.current = ctrl
    const timer = setTimeout(() => ctrl.abort(new DOMException('No reply in time', 'TimeoutError')), TIMEOUT_MS)
    const id = () => `m${nextId.current++}`
    dispatch({ type: 'asked', id: id(), question, retryOf })
    try {
      const reply = await askQuestion({ question, sessionId }, { signal: ctrl.signal })
      if (request.current === ctrl) dispatch({ type: 'answered', id: id(), reply })
    } catch (error) {
      if (request.current === ctrl) dispatch({ type: 'failed', id: id(), text: askErrorText(ctrl.signal.reason ?? error), question })
    } finally {
      clearTimeout(timer)
      if (request.current === ctrl) request.current = null
    }
  }, [sessionId])

  const ask = useCallback((question) => send(question), [send])
  const retry = useCallback((message) => send(message.question, message.id), [send])

  const stop = useCallback((question) => {
    const ctrl = request.current
    if (!ctrl) return
    request.current = null
    ctrl.abort()
    dispatch({ type: 'failed', id: `m${nextId.current++}`, text: 'Stopped.', question })
  }, [])

  const reset = useCallback(() => {
    request.current?.abort()
    request.current = null
    // Best effort: if this fails, the server still forgets the chat after 30 idle minutes.
    if (sessionId) resetChat(sessionId).catch(() => {})
    dispatch({ type: 'reset' })
  }, [sessionId])

  const value = useMemo(() => ({ messages, pending, ask, retry, stop, reset }),
    [messages, pending, ask, retry, stop, reset])
  return <AskContext.Provider value={value}>{children}</AskContext.Provider>
}

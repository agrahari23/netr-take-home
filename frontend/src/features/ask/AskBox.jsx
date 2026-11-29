import { useCallback, useRef, useState } from 'react'
import { useAsk } from '../../hooks/useAsk'
import { useDismiss } from '../../hooks/useDismiss'
import { useLockPage } from '../../hooks/useLockPage'
import { AskInput } from './AskInput'
import { ChatPanel } from './ChatPanel'

/**
 * Closed: an input fixed to the bottom of every page. Open: a modal over a blurred page (centred on desktop,
 * at the bottom on phones). It closes with Escape, the close button or a click on the blurred page.
 * The input is the same element in both, so opening never loses focus or typed text.
 */
export function AskBox() {
  const { ask, messages, pending } = useAsk()
  const [open, setOpen] = useState(false)
  const layer = useRef(null)
  const input = useRef(null)
  const close = useCallback(() => {
    setOpen(false)
    input.current?.blur()   // so focusing the input again reopens the chat
  }, [])
  // The layer includes the backdrop, which closes on a full click. Closing on pointer-down instead would let
  // the rest of a tap land on whatever is underneath.
  useDismiss(layer, open, close)
  useLockPage(open)

  const send = (question) => {
    setOpen(true)
    ask(question)
    input.current?.focus()
  }

  const chatting = messages.length > 0 || pending
  return (
    <div ref={layer}
         className={`fixed inset-x-0 bottom-0 z-40 flex justify-center px-3 sm:px-6 ${
           open ? 'top-0 items-end sm:items-center' : 'pointer-events-none items-end'}`}
         style={{ paddingBottom: 'max(0.75rem, env(safe-area-inset-bottom))' }}>
      {open && <div data-backdrop aria-hidden="true" onClick={close} className="ask-backdrop absolute inset-0 bg-black/35 backdrop-blur-md" />}
      <section role={open ? 'dialog' : undefined} aria-modal={open || undefined} aria-label="Ask about your data"
               className={`pointer-events-auto relative flex w-full flex-col overflow-hidden bg-surface ${
                 open
                   ? `ask-modal max-h-[90dvh] max-w-4xl rounded-3xl shadow-2xl sm:max-h-[84dvh] ${chatting ? 'h-[48rem]' : ''}`
                   : 'max-w-3xl rounded-2xl border border-axis shadow-xl'}`}>
        {open && <ChatPanel onAsk={send} onClose={close} />}
        <AskInput inputRef={input} open={open} onFocus={() => setOpen(true)} onSend={send} />
      </section>
    </div>
  )
}

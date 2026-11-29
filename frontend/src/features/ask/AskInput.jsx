import { useLayoutEffect, useState } from 'react'
import { useAsk } from '../../hooks/useAsk'

const MAX_CHARS = 500         // same as MAX_QUESTION_CHARS in backend/app/config/ask.py
const SHOW_COUNT_AT = 400

/** Enter sends, Shift+Enter adds a line. The box grows with the text, up to a few lines. */
export function AskInput({ inputRef, open, onFocus, onSend }) {
  const { messages, pending, stop } = useAsk()
  const [text, setText] = useState('')
  const canSend = text.trim() !== '' && !pending

  useLayoutEffect(() => {
    const el = inputRef.current
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`
  }, [text, inputRef])

  const submit = (e) => {
    e.preventDefault()
    if (!canSend) return
    onSend(text.trim())
    setText('')
  }
  const onKeyDown = (e) => {
    // isComposing: Enter is choosing a suggestion on a Hindi/Japanese/etc. keyboard, not sending
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) submit(e)
  }
  const lastQuestion = messages.findLast((m) => m.role === 'user')?.text

  return (
    <form onSubmit={submit}
          className={`flex shrink-0 items-end gap-2 p-2 ${
            open ? 'm-3 rounded-2xl border border-axis focus-within:border-ink focus-within:ring-1 focus-within:ring-ink sm:mx-6 sm:mb-6' : ''}`}>
      <textarea ref={inputRef} rows={1} value={text} maxLength={MAX_CHARS} aria-label="Your question"
                placeholder="Ask a question…"
                onChange={(e) => setText(e.target.value)} onFocus={onFocus} onKeyDown={onKeyDown}
                className="min-w-0 flex-1 resize-none bg-transparent px-2 py-2 sm:px-3 outline-none placeholder:text-ink-2" />
      {text.length >= SHOW_COUNT_AT && (
        <span className="tnum pb-2.5 text-xs text-ink-2">{text.length}/{MAX_CHARS}</span>
      )}
      {pending ? (
        <button type="button" onClick={() => stop(lastQuestion)}
                className="rounded-xl border border-axis px-4 sm:px-5 py-2 font-semibold hover:bg-wash">Stop</button>
      ) : (
        <button type="submit" disabled={!canSend}
                className="rounded-xl bg-ink px-4 sm:px-5 py-2 font-semibold text-surface disabled:bg-wash disabled:text-ink-2">Ask</button>
      )}
    </form>
  )
}

import { useEffect, useRef } from 'react'
import { useAsk } from '../../hooks/useAsk'
import { useDashboardData } from '../../hooks/useDashboard'
import { shortDay } from '../../lib/format'
import { Message } from './Message'
import { QuestionButtons } from './QuestionButtons'

const SUGGESTIONS = [
  'How visible were we yesterday?',
  'How did we do on protein bar this week?',
  'Where did we lose ground, and who gained?',
  'Is anything out of stock?',
]

function Welcome({ onAsk }) {
  const { meta } = useDashboardData()
  return (
    <div className="py-2">
      <h3 className="text-xl font-semibold sm:text-2xl tracking-tight">What would you like to know?</h3>
      <p className="mt-2 text-sm text-ink-2">
        Answers come from the same data as this page ({shortDay(meta.days[0])}–{shortDay(meta.latest_day)}).
        “Yesterday” means the latest day, {shortDay(meta.latest_day)}. This chat isn't saved.
      </p>
      <QuestionButtons label="Example questions" questions={SUGGESTIONS} onAsk={onAsk}
                       className="mt-4 grid gap-2 sm:mt-5 sm:grid-cols-2 sm:gap-3" />
    </div>
  )
}

/** What to ask next, only under the latest reply: older ones would be about an earlier part of the chat. */
function AskNext({ questions, onAsk }) {
  return (
    <div>
      <p className="mb-2 text-sm font-semibold text-ink-2">Ask next</p>
      <QuestionButtons label="Ask next" questions={questions} onAsk={onAsk} className="grid gap-2" />
    </div>
  )
}

function LookingUp() {
  return (
    <p className="flex items-center gap-3 text-ink-2">
      <span aria-hidden="true" className="flex gap-1">
        {[0, 1, 2].map((i) => (
          <span key={i} className="size-2 animate-pulse rounded-full bg-ink motion-reduce:animate-none" style={{ animationDelay: `${i * 200}ms` }} />
        ))}
      </span>
      Looking up the data…
    </p>
  )
}

export function ChatPanel({ onAsk, onClose }) {
  const { messages, pending, reset } = useAsk()
  const end = useRef(null)
  const next = pending ? [] : messages.at(-1)?.suggestions ?? []
  useEffect(() => {
    // Follow the conversation, but let the welcome text start at the top.
    if (messages.length > 0 || pending) end.current?.scrollIntoView({ block: 'nearest' })
  }, [messages, pending])

  return (
    <>
      <header className="flex shrink-0 items-center justify-between gap-3 border-b border-line px-4 py-3 sm:px-6 sm:py-4">
        <div className="flex min-w-0 items-center gap-3">
          <span aria-hidden="true" className="grid size-10 shrink-0 place-items-center rounded-full bg-ink text-lg text-surface max-[359px]:hidden">✦</span>
          <div className="min-w-0">
            <h2 className="leading-tight whitespace-nowrap sm:text-lg font-semibold">Ask<span className="max-sm:hidden"> about your data</span></h2>
            <p className="text-sm text-ink-2 max-sm:hidden">Visibility, competitors and stock</p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2 text-sm">
          {messages.length > 0 && (
            <button type="button" onClick={reset} className="rounded-full border border-axis px-3 py-1.5 whitespace-nowrap hover:bg-wash">New chat</button>
          )}
          <button type="button" onClick={onClose} aria-label="Close chat"
                  className="grid size-10 place-items-center rounded-full hover:bg-wash">✕</button>
        </div>
      </header>
      <div role="log" aria-live="polite"
           className="min-h-0 flex-1 space-y-6 overflow-y-auto overscroll-contain p-4 sm:px-6 sm:py-5">
        {messages.length === 0 && !pending && <Welcome onAsk={onAsk} />}
        {messages.map((m) => <Message key={m.id} message={m} />)}
        {next.length > 0 && <AskNext questions={next} onAsk={onAsk} />}
        {pending && <LookingUp />}
        <div ref={end} />
      </div>
    </>
  )
}

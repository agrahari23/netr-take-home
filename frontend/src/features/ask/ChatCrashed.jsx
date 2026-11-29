import { useAsk } from '../../hooks/useAsk'

/** Shown in place of the ask-box if it crashes. The dashboard carries on. */
export function ChatCrashed({ onRestart }) {
  const { reset } = useAsk()
  const restart = () => {
    reset()       // clear the chat first: whatever crashed it may be in there
    onRestart()
  }
  return (
    <div role="alert" className="fixed inset-x-3 bottom-3 z-40 mx-auto flex max-w-3xl flex-wrap items-center justify-between gap-3 rounded-2xl border border-axis bg-surface p-4 shadow-xl">
      <p className="text-sm"><span className="text-down">⊘ The chat stopped working.</span> The dashboard isn't affected.</p>
      <button type="button" onClick={restart} className="rounded-lg border border-axis px-3 py-1.5 text-sm hover:bg-wash">Start a new chat</button>
    </div>
  )
}

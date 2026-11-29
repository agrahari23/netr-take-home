import { useAsk } from '../../hooks/useAsk'
import { AnswerText } from './AnswerText'
import { EvidenceList } from './EvidenceList'

/** What the server's check found. 'answered' claims only what was checked: the figures, not the wording. */
const STATUS = {
  answered: { className: 'text-up', text: '✓ Every figure was found in the data below' },
  unverified: { className: 'text-warn', text: '! No checked answer to show' },
  declined: { className: 'text-ink-2', text: 'No answer from this data' },
  blocked: { className: 'text-ink-2', text: 'Not something I can do' },
}

function ErrorMessage({ message }) {
  const { pending, retry } = useAsk()
  return (
    <div role="alert" className="text-sm">
      <p className="text-down">⊘ {message.text}</p>
      <button type="button" disabled={pending} onClick={() => retry(message)}
              className="mt-2 rounded-lg border border-axis px-3 py-1 hover:bg-wash disabled:text-ink-2">Try again</button>
    </div>
  )
}

export function Message({ message }) {
  if (message.role === 'user') {
    return <p className="ml-auto w-fit max-w-[85%] whitespace-pre-line break-words rounded-2xl rounded-br-md bg-ink px-4 py-2.5 text-surface">{message.text}</p>
  }
  if (message.role === 'error') return <ErrorMessage message={message} />

  const status = STATUS[message.status]
  return (
    <div>
      {message.memoryExpired && (
        <p className="mb-1 text-xs text-ink-2">The earlier chat had expired, so this was answered without it.</p>
      )}
      <AnswerText text={message.text} />
      <p className={`mt-1.5 text-xs ${status.className}`}>{status.text}</p>
      <EvidenceList evidence={message.evidence} />
    </div>
  )
}

/** Questions the reader can ask with one tap: the welcome screen's, and "Ask next" under the latest reply. */
export function QuestionButtons({ label, questions, onAsk, className = '' }) {
  return (
    <div role="group" aria-label={label} className={className}>
      {questions.map((q) => (
        <button key={q} type="button" onClick={() => onAsk(q)}
                className="group flex items-center justify-between gap-3 rounded-2xl border border-line px-4 py-3 text-left transition-colors hover:border-ink hover:bg-wash max-sm:text-sm">
          {q}
          <span aria-hidden="true" className="text-ink-2 group-hover:text-ink">→</span>
        </button>
      ))}
    </div>
  )
}

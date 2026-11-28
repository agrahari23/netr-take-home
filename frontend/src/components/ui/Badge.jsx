// Status label: icon + word + colour, never colour alone. Add a kind here, not an if-branch elsewhere.
const KINDS = {
  down: { tone: 'text-down', icon: '▼' },
  up: { tone: 'text-up', icon: '✓' },
  warn: { tone: 'text-warn', icon: '◐' },
  stock: { tone: 'text-down', icon: '⊘' },
  neutral: { tone: 'text-ink-2', icon: '•' },
}

export function Badge({ kind = 'neutral', caps = true, children, className = '' }) {
  const { tone, icon } = KINDS[kind] ?? KINDS.neutral
  const text = caps ? 'text-xs uppercase tracking-wide' : 'text-sm'
  return (
    <span className={`inline-flex items-center gap-1 font-semibold ${text} ${tone} ${className}`}>
      <span aria-hidden="true">{icon}</span>
      {children}
    </span>
  )
}

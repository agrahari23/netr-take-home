import { useCallback, useId, useRef, useState } from 'react'
import { useDismiss } from '../../hooks/useDismiss'

/**
 * A "?" that explains a term. Opens on hover, keyboard focus AND tap (phones have no hover).
 * Escape or a tap outside closes it.
 */
export function InfoTip({ label, children }) {
  const [open, setOpen] = useState(false)
  const id = useId()
  const ref = useRef(null)
  const close = useCallback(() => setOpen(false), [])
  useDismiss(ref, open, close)

  return (
    <span ref={ref} className="relative inline-block align-middle"
          onMouseEnter={() => setOpen(true)} onMouseLeave={close}>
      <button type="button" aria-label={`What is ${label}?`} aria-expanded={open} aria-describedby={open ? id : undefined}
              onClick={() => setOpen((o) => !o)} onFocus={() => setOpen(true)} onBlur={close}
              className="ml-1 inline-flex h-6 w-6 items-center justify-center rounded-full border border-axis text-[11px] font-semibold text-ink-2 hover:text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-ink">
        ?
      </button>
      {open && (
        <span role="tooltip" id={id}
              className="absolute left-0 top-8 z-20 w-72 max-w-[calc(100vw-2.5rem)] rounded-lg border border-line bg-surface p-3 text-left text-sm font-normal normal-case tracking-normal text-ink shadow-lg">
          {children}
        </span>
      )}
    </span>
  )
}

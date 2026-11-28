import { useEffect } from 'react'

/** Call `onDismiss` on Escape or a pointer-down outside `ref`, while `active`. */
export function useDismiss(ref, active, onDismiss) {
  useEffect(() => {
    if (!active) return undefined
    const onKey = (e) => { if (e.key === 'Escape') onDismiss() }
    const onPointer = (e) => { if (!ref.current?.contains(e.target)) onDismiss() }
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onPointer)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('pointerdown', onPointer)
    }
  }, [ref, active, onDismiss])
}

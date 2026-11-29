import { useEffect } from 'react'

/**
 * While `active`, the page behind a modal can't be scrolled, clicked or reached with Tab.
 * Undone on cleanup, so a modal that crashes can't leave the page locked.
 */
export function useLockPage(active) {
  useEffect(() => {
    if (!active) return undefined
    const root = document.documentElement
    const page = document.querySelector('main')
    const overflow = root.style.overflow
    root.style.overflow = 'hidden'
    page?.setAttribute('inert', '')
    return () => {
      root.style.overflow = overflow
      page?.removeAttribute('inert')
    }
  }, [active])
}

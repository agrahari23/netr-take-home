import { useSyncExternalStore } from 'react'

// Tiny hash router: "#/quality" -> "quality"; anything else (incl. in-page anchors like "#data-notes") -> "dashboard".
const subscribe = (cb) => {
  window.addEventListener('hashchange', cb)
  return () => window.removeEventListener('hashchange', cb)
}
const snapshot = () => {
  const h = window.location.hash
  return h.startsWith('#/') && h.length > 2 ? h.slice(2) : 'dashboard'
}

export function useHashRoute() {
  return useSyncExternalStore(subscribe, snapshot, () => 'dashboard')
}

export const routeHref = (route) => (route === 'dashboard' ? '#/' : `#/${route}`)

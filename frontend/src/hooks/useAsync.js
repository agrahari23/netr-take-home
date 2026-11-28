import { useCallback, useEffect, useEffectEvent, useState } from 'react'

/**
 * Run an async loader and expose { status, data, error, reload }.
 *
 * - Each run is identified by a key built from `deps` (+ reload count). A result is only shown if it
 *   belongs to the CURRENT key, so a slow old response can never overwrite a newer one.
 * - "loading" is derived (no result for the current key yet), not set inside the effect.
 * - The previous request is aborted when deps change or the component unmounts.
 * - The loader receives an AbortSignal: pass it to the api/endpoints call.
 *
 * status: 'idle' (enabled=false) | 'loading' | 'success' | 'error'
 */
export function useAsync(loader, deps, { enabled = true } = {}) {
  const [reloads, setReloads] = useState(0)
  const [result, setResult] = useState({ key: null, data: null, error: null })
  const key = JSON.stringify([deps, reloads])
  const run = useEffectEvent((signal) => loader(signal))

  useEffect(() => {
    if (!enabled) return undefined
    const ctrl = new AbortController()
    run(ctrl.signal).then(
      (data) => { if (!ctrl.signal.aborted) setResult({ key, data, error: null }) },
      (error) => { if (!ctrl.signal.aborted) setResult({ key, data: null, error }) },
    )
    return () => ctrl.abort()
  }, [key, enabled])

  const reload = useCallback(() => setReloads((n) => n + 1), [])
  if (!enabled) return { status: 'idle', data: null, error: null, reload }
  if (result.key !== key) return { status: 'loading', data: null, error: null, reload }
  return { status: result.error ? 'error' : 'success', data: result.data, error: result.error, reload }
}

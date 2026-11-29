import { API_BASE } from '../api/client'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { AskBox } from '../features/ask/AskBox'
import { ChatCrashed } from '../features/ask/ChatCrashed'
import { useDashboard } from '../hooks/useDashboard'
import { useHashRoute } from '../hooks/useHashRoute'
import { Dashboard } from './Dashboard'
import { DataQuality } from './DataQuality'

const PAGES = { dashboard: Dashboard, quality: DataQuality }

function LoadError({ error, onRetry }) {
  return (
    <div className="py-10">
      <p className="font-semibold text-down">⊘ Can't load the data</p>
      <p className="mt-1 text-sm text-ink-2">{error.message}</p>
      <p className="mt-3 text-sm">Is the API running at <code>{API_BASE}</code>? Start it with
        <code className="ml-1 rounded bg-wash px-1">cd backend && uvicorn app.main:app --port 8000</code></p>
      <button type="button" onClick={onRetry} className="mt-4 rounded-lg border border-axis px-3 py-1.5 text-sm">Try again</button>
    </div>
  )
}

/** Layout + load states + which page. Pages only render once the data is loaded. */
export function AppShell() {
  const { status, error, reload } = useDashboard()
  const Page = PAGES[useHashRoute()] ?? Dashboard
  return (
    <>
      {/* Bottom padding leaves room for the fixed ask-box, so it never covers the end of the page. */}
      <main className="mx-auto max-w-7xl space-y-5 px-4 pb-28 pt-5 sm:px-6 sm:pb-32 sm:pt-8 lg:px-10">
        {status === 'loading' && <p className="py-10 text-ink-2">Loading…</p>}
        {status === 'error' && <LoadError error={error} onRetry={reload} />}
        {status === 'success' && <Page />}
      </main>
      {status === 'success' && (
        <ErrorBoundary fallback={({ reset: restart }) => <ChatCrashed onRestart={restart} />}>
          <AskBox />
        </ErrorBoundary>
      )}
    </>
  )
}

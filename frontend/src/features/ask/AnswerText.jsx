import { lazy, Suspense } from 'react'
import { ErrorBoundary } from '../../components/ErrorBoundary'

const Markdown = lazy(() => import('./Markdown'))

/** Formatted answer. While the formatter loads, or if it can't load or crashes, the same text is shown plain. */
export function AnswerText({ text }) {
  const plain = <p className="whitespace-pre-line break-words">{text}</p>
  return (
    <ErrorBoundary fallback={plain}>
      <Suspense fallback={plain}>
        <Markdown text={text} />
      </Suspense>
    </ErrorBoundary>
  )
}

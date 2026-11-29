function EvidenceTable({ columns, rows }) {
  return (
    <div className="mt-2 max-h-64 overflow-auto">
      <table className="tnum w-full text-left text-xs">
        <thead>
          <tr>{columns.map((c, i) => <th key={i} className="sticky top-0 whitespace-nowrap bg-surface py-1 pr-4 font-medium text-ink-2">{c}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, r) => (
            <tr key={r} className="border-t border-line">
              {row.map((cell, i) => <td key={i} className="min-w-16 py-1 pr-4 align-top">{cell ?? '–'}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** Exactly what the answer was written from and checked against, one collapsed row per lookup. */
export function EvidenceList({ evidence }) {
  if (evidence.length === 0) return null
  return (
    <div className="mt-2 space-y-1.5">
      {evidence.map((e, i) => (
        <details key={i} className="rounded-lg border border-line px-3 py-2 text-sm">
          <summary className="cursor-pointer">
            <span className="font-medium">Data used: {e.title}</span>
            {e.scope && <span className="text-ink-2"> · {e.scope}</span>}
          </summary>
          {e.rows.length > 0 && <EvidenceTable columns={e.columns} rows={e.rows} />}
          {e.notes.length > 0 && (
            <ul className="mt-2 space-y-1 text-xs text-ink-2">{e.notes.map((n, j) => <li key={j}>{n}</li>)}</ul>
          )}
          {e.sql && <pre className="mt-2 overflow-x-auto whitespace-pre-wrap rounded bg-wash p-2 text-xs">{e.sql}</pre>}
        </details>
      ))}
    </div>
  )
}

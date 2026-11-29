// Checks a reply before it reaches the page, so an unexpected one is a clear error, not a crash while rendering.
const STATUSES = ['answered', 'declined', 'blocked', 'unverified']

export class BadReplyError extends Error {
  name = 'BadReplyError'
}

const MAX_SUGGESTIONS = 3

const list = (v) => (Array.isArray(v) ? v : [])
const text = (v) => (typeof v === 'string' ? v : '')
const cell = (v) => (v == null || typeof v === 'string' || typeof v === 'number' ? v : String(v))

function parseEvidence(e) {
  if (e === null || typeof e !== 'object') throw new BadReplyError('evidence item is not an object')
  return {
    title: text(e.title) || 'Lookup',
    scope: text(e.scope),
    columns: list(e.columns).map(String),
    rows: list(e.rows).map((row) => list(row).map(cell)),
    notes: list(e.notes).map(String),
    sql: text(e.sql) || null,
  }
}

export function parseAskReply(body) {
  if (!text(body?.answer).trim() || !text(body.session_id) || !STATUSES.includes(body.status)) {
    throw new BadReplyError('missing or unknown fields')
  }
  const evidence = list(body.evidence).map(parseEvidence)
  // The page says "every figure was found in the data below", so there has to be data below.
  if (body.status === 'answered' && evidence.length === 0) throw new BadReplyError('answer without evidence')
  return {
    answer: body.answer,
    status: body.status,
    sessionId: body.session_id,
    evidence,
    // Optional extras: a bad one is dropped, not an error. Duplicates would also clash as React keys.
    suggestions: [...new Set(list(body.suggestions).filter((q) => text(q).trim()))].slice(0, MAX_SUGGESTIONS),
    memoryExpired: body.memory_expired === true,
  }
}

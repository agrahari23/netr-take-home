// One function per backend route. Components and hooks depend on these, never on fetch/URLs.
import { parseAskReply } from './askReply'
import { getJson, postJson } from './client'

export const fetchMeta = (opts) => getJson('/api/meta', {}, opts)
export const fetchSummary = (opts) => getJson('/api/summary', {}, opts)
export const fetchLosses = (opts) => getJson('/api/losses', {}, opts)
export const fetchOutages = (opts) => getJson('/api/stock/outages', {}, opts)
export const fetchQuality = (opts) => getJson('/api/quality', {}, opts)
/** Every brand's share for a current window vs a baseline window (both { start, end }). */
export const fetchCompetitors = ({ current, baseline } = {}, opts) =>
  getJson('/api/competitors', {
    current_start: current?.start, current_end: current?.end,
    baseline_start: baseline?.start, baseline_end: baseline?.end,
  }, opts)

/** Daily first-screen share for one brand, optionally scoped to a keyword / city / store. */
export const fetchTrend = ({ brand, keyword, city, storeId } = {}, opts) =>
  getJson('/api/visibility/trend', { brand, keyword, city, store_id: storeId }, opts)

/** The exact ranked list one shopper saw. */
export const fetchSerp = ({ storeId, keyword, day }, opts) =>
  getJson('/api/serp', { store_id: storeId, keyword, day }, opts)

/** Ask a question in plain English. Pass the sessionId from the last answer to continue that chat. */
export const askQuestion = async ({ question, sessionId }, opts) =>
  parseAskReply(await postJson('/api/ask', { question, session_id: sessionId }, opts))

/** Make the server forget a chat. */
export const resetChat = (sessionId, opts) => postJson('/api/ask/reset', { session_id: sessionId }, opts)

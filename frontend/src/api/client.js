// The only module that knows about HTTP. Everything else calls api/endpoints.js.
export const API_BASE = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000'

export class ApiError extends Error {
  /** explained: `detail` is a message our API wrote for people, not just the HTTP status. */
  constructor(status, detail, explained = false) {
    super(`${status} ${detail}`)
    this.status = status
    this.detail = detail
    this.explained = explained
  }
}

async function request(url, init) {
  const res = await fetch(url, init)
  if (!res.ok) {
    let detail = res.statusText
    let explained = false
    try {
      const body = await res.json()
      explained = typeof body.detail === 'string'
      detail = explained ? body.detail : JSON.stringify(body.detail)
    } catch {
      /* body wasn't JSON: keep statusText */
    }
    throw new ApiError(res.status, detail, explained)
  }
  return res.status === 204 ? null : res.json()
}

export function getJson(path, params = {}, { signal } = {}) {
  const url = new URL(API_BASE + path)
  Object.entries(params).forEach(([k, v]) => {
    if (v != null) url.searchParams.set(k, v)
  })
  return request(url, { signal })
}

export function postJson(path, body, { signal } = {}) {
  return request(API_BASE + path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal,
  })
}

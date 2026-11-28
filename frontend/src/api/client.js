// The only module that knows about HTTP. Everything else calls api/endpoints.js.
export const API_BASE = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000'

export class ApiError extends Error {
  constructor(status, detail) {
    super(`${status} ${detail}`)
    this.status = status
    this.detail = detail
  }
}

export async function getJson(path, params = {}, { signal } = {}) {
  const url = new URL(API_BASE + path)
  Object.entries(params).forEach(([k, v]) => {
    if (v != null) url.searchParams.set(k, v)
  })
  const res = await fetch(url, { signal })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      /* body wasn't JSON: keep statusText */
    }
    throw new ApiError(res.status, detail)
  }
  return res.json()
}

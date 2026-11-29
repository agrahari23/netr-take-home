import { ApiError } from '../api/client'

/** What to tell the reader when a question fails: what happened, and what to do. Never raw technical text. */
export function askErrorText(error) {
  if (error?.name === 'TimeoutError') return 'That took too long, so I stopped waiting. Try a narrower question.'
  if (error?.name === 'BadReplyError' || error?.name === 'SyntaxError') {     // SyntaxError: it wasn't JSON
    return "The assistant's reply couldn't be read, so it isn't shown. Please try again."
  }
  if (error instanceof ApiError) {
    if (error.status === 422) return "That question couldn't be sent. Try a shorter or simpler one."
    if (error.explained) return error.detail
    return `The assistant had a problem (error ${error.status}). Please try again.`
  }
  if (error?.name === 'TypeError') {       // how fetch reports that it got no response at all
    return navigator.onLine
      ? "Can't reach the assistant. Check that the API is running, then try again."
      : "You're offline. Reconnect, then try again."
  }
  return 'Something went wrong. Please try again.'
}

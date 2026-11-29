// The chat's state changes, kept pure. A message is one of:
//   { id, role: 'user', text }
//   { id, role: 'assistant', text, status, evidence, suggestions, memoryExpired }
//   { id, role: 'error', text, question }     (question: what Retry sends again)
export const initialChat = { messages: [], pending: false, sessionId: null }

export function askReducer(state, action) {
  switch (action.type) {
    case 'asked': {
      // A retry replaces the failed attempt instead of repeating the question.
      const messages = action.retryOf
        ? state.messages.filter((m) => m.id !== action.retryOf)
        : [...state.messages, { id: action.id, role: 'user', text: action.question }]
      return { ...state, messages, pending: true }
    }
    case 'answered':
      return {
        pending: false,
        sessionId: action.reply.sessionId,
        messages: [...state.messages, {
          id: action.id, role: 'assistant', text: action.reply.answer, status: action.reply.status,
          evidence: action.reply.evidence, suggestions: action.reply.suggestions, memoryExpired: action.reply.memoryExpired,
        }],
      }
    case 'failed':
      return {
        ...state,
        pending: false,
        messages: [...state.messages, { id: action.id, role: 'error', text: action.text, question: action.question }],
      }
    case 'reset':
      return initialChat
    default:
      throw new Error(`unknown action ${action.type}`)
  }
}

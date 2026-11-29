import { createContext } from 'react'

/** { status, data, error, reload } for the whole page. Provided by <DashboardProvider>. */
export const DashboardContext = createContext(null)

/** { selectedKey, selectedLoss, select } for the "where we lost ground" row. Provided by <SelectionProvider>. */
export const SelectionContext = createContext(null)

/** { messages, pending, ask, stop, retry, reset } for the ask-box chat. Provided by <AskProvider>. */
export const AskContext = createContext(null)

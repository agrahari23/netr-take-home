import { useContext } from 'react'
import { DashboardContext } from '../contexts/contexts'

/** { status, data, error, reload } for the whole page. */
export function useDashboard() {
  const ctx = useContext(DashboardContext)
  if (!ctx) throw new Error('useDashboard must be used inside <DashboardProvider>')
  return ctx
}

/** The loaded page data. Only for components rendered after status === 'success'. */
export function useDashboardData() {
  const { data } = useDashboard()
  if (!data) throw new Error('useDashboardData called before the dashboard loaded')
  return data
}

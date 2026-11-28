import { DashboardProvider } from './contexts/DashboardProvider'
import { AppShell } from './pages/AppShell'

export default function App() {
  return (
    <DashboardProvider>
      <AppShell />
    </DashboardProvider>
  )
}

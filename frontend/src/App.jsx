import { AskProvider } from './contexts/AskProvider'
import { DashboardProvider } from './contexts/DashboardProvider'
import { AppShell } from './pages/AppShell'

export default function App() {
  return (
    <DashboardProvider>
      <AskProvider>
        <AppShell />
      </AskProvider>
    </DashboardProvider>
  )
}

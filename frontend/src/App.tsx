import { useState, useEffect } from 'react'
import { api } from './api/client'
import type { ActionPreviewRequest } from './types'
import { Navbar } from './components/Navbar'
import type { TabId } from './components/Navbar'
import { ActionDrawer } from './components/ActionDrawer'
import { FlagDossier } from './components/FlagDossier'

// Pages
import { Login } from './pages/Login'
import { Inventory } from './pages/Inventory'
import { FlowRoutes } from './pages/FlowRoutes'
import { AttackSurface } from './pages/AttackSurface'
import { Timeline } from './pages/Timeline'
import { LeakRadar } from './pages/LeakRadar'
import { PolicyBoard } from './pages/PolicyBoard'
import { AIChat } from './pages/AIChat'
import { Incidents } from './pages/Incidents'
import { Constellation } from './pages/Constellation'
import { AccessGraph } from './pages/AccessGraph'
import { Targeting } from './pages/Targeting'
import { LabAndGatekeeper } from './pages/LabAndGatekeeper'

export function App() {
  const [user, setUser] = useState<{ username: string; role: string } | null>(null)
  const [authChecked, setAuthChecked] = useState(false)
  const [activeTab, setActiveTab] = useState<TabId>('inventory')

  // Modals / Drawers
  const [isActionDrawerOpen, setIsActionDrawerOpen] = useState(false)
  const [actionRequest, setActionRequest] = useState<ActionPreviewRequest | null>(null)
  const [selectedFlagForDossier, setSelectedFlagForDossier] = useState<string | null>(null)

  useEffect(() => {
    api
      .getMe()
      .then((u) => setUser(u))
      .catch(() => setUser(null))
      .finally(() => setAuthChecked(true))

    const handleUnauthorized = () => {
      setUser(null)
    }
    window.addEventListener('flagatlas-unauthorized', handleUnauthorized)
    return () => window.removeEventListener('flagatlas-unauthorized', handleUnauthorized)
  }, [])

  const handleLogout = async () => {
    try {
      await api.logout()
    } catch {
      // ignore
    }
    setUser(null)
  }

  const handleOpenActionForFlag = (
    flagName: string,
    environment: string,
    targetEnabled: boolean,
    reason?: string
  ) => {
    setActionRequest({
      flag_name: flagName,
      environment,
      target_state: { enabled: targetEnabled },
      reason: reason || `Manual toggle of ${flagName} in ${environment}`,
    })
    setIsActionDrawerOpen(true)
  }

  if (!authChecked) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center text-slate-400 font-mono text-sm">
        Initializing FlagAtlas Security Plane...
      </div>
    )
  }

  if (!user) {
    return <Login onLoginSuccess={(u) => setUser(u)} />
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans">
      {/* Global Navigation Header */}
      <Navbar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        user={user}
        onLogout={handleLogout}
        onOpenActionDrawer={() => {
          setActionRequest(null)
          setIsActionDrawerOpen(true)
        }}
      />

      {/* Main Tab Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {activeTab === 'inventory' && (
          <Inventory
            onSelectFlag={(name) => setSelectedFlagForDossier(name)}
            onToggleAction={handleOpenActionForFlag}
          />
        )}
        {activeTab === 'flow' && <FlowRoutes />}
        {activeTab === 'attack' && <AttackSurface />}
        {activeTab === 'timeline' && <Timeline />}
        {activeTab === 'leaks' && <LeakRadar />}
        {activeTab === 'policies' && (
          <PolicyBoard onRemediate={handleOpenActionForFlag} />
        )}
        {activeTab === 'ai' && (
          <AIChat
            onCitationClick={(flag) => setSelectedFlagForDossier(flag)}
          />
        )}
        {activeTab === 'incidents' && (
          <Incidents onProposeRollback={handleOpenActionForFlag} />
        )}
        {activeTab === 'constellation' && (
          <Constellation onSelectFlag={(name) => setSelectedFlagForDossier(name)} />
        )}
        {activeTab === 'access' && <AccessGraph />}
        {activeTab === 'targeting' && <Targeting />}
        {activeTab === 'lab' && <LabAndGatekeeper />}
      </main>

      {/* Hero Action Drawer */}
      <ActionDrawer
        isOpen={isActionDrawerOpen}
        onClose={() => setIsActionDrawerOpen(false)}
        initialRequest={actionRequest}
        onSuccess={() => {
          // Trigger refresh event or reload
        }}
      />

      {/* Flag Dossier Slide-Over */}
      <FlagDossier
        flagName={selectedFlagForDossier}
        onClose={() => setSelectedFlagForDossier(null)}
        onActionClick={handleOpenActionForFlag}
      />
    </div>
  )
}
export default App

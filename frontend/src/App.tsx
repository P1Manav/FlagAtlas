import React, { useState, useEffect, useCallback, Suspense, lazy } from 'react'
import { api } from './api/client'
import type { ActionPreviewRequest, FlagItem } from './types'
import { Navbar } from './components/Navbar'
import type { TabId } from './components/Navbar'
import { ActionDrawer } from './components/ActionDrawer'
import { FlagDossier } from './components/FlagDossier'
import { GlossaryDrawer, runGuidedTour } from './components/HelpAndGlossary'
import { CommandPalette } from './ui/CommandPalette'
import { Skeleton } from './ui'

// Lazy loaded views for code splitting
const Login = lazy(() => import('./pages/Login').then(m => ({ default: m.Login })))
const StartHere = lazy(() => import('./pages/StartHere').then(m => ({ default: m.StartHere })))
const Inventory = lazy(() => import('./pages/Inventory').then(m => ({ default: m.Inventory })))
const FlowRoutes = lazy(() => import('./pages/FlowRoutes').then(m => ({ default: m.FlowRoutes })))
const AttackSurface = lazy(() => import('./pages/AttackSurface').then(m => ({ default: m.AttackSurface })))
const ExperimentGuard = lazy(() => import('./pages/ExperimentGuard').then(m => ({ default: m.ExperimentGuard })))
const Timeline = lazy(() => import('./pages/Timeline').then(m => ({ default: m.Timeline })))
const LeakRadar = lazy(() => import('./pages/LeakRadar').then(m => ({ default: m.LeakRadar })))
const PolicyBoard = lazy(() => import('./pages/PolicyBoard').then(m => ({ default: m.PolicyBoard })))
const AIChat = lazy(() => import('./pages/AIChat').then(m => ({ default: m.AIChat })))
const Incidents = lazy(() => import('./pages/Incidents').then(m => ({ default: m.Incidents })))
const Constellation = lazy(() => import('./pages/Constellation').then(m => ({ default: m.Constellation })))
const AccessGraph = lazy(() => import('./pages/AccessGraph').then(m => ({ default: m.AccessGraph })))
const Targeting = lazy(() => import('./pages/Targeting').then(m => ({ default: m.Targeting })))
const LabAndGatekeeper = lazy(() => import('./pages/LabAndGatekeeper').then(m => ({ default: m.LabAndGatekeeper })))

const PATH_TO_TAB: Record<string, TabId> = {
  '/': 'start',
  '/start': 'start',
  '/inventory': 'inventory',
  '/flow': 'flow',
  '/attack': 'attack',
  '/experiments': 'experiments',
  '/timeline': 'timeline',
  '/leaks': 'leaks',
  '/policies': 'policies',
  '/ai': 'ai',
  '/incidents': 'incidents',
  '/constellation': 'constellation',
  '/access': 'access',
  '/targeting': 'targeting',
  '/lab': 'lab',
}

function initialTabFromUrl(): TabId {
  const path = (window.location.pathname || '/').replace(/\/+$/, '') || '/'
  return PATH_TO_TAB[path] || 'start'
}

export function App() {
  const [user, setUser] = useState<{ username: string; role: string } | null>(null)
  const [authChecked, setAuthChecked] = useState(false)
  const [activeTab, setActiveTab] = useState<TabId>(initialTabFromUrl)

  // Modals / Drawers
  const [isActionDrawerOpen, setIsActionDrawerOpen] = useState(false)
  const [actionRequest, setActionRequest] = useState<ActionPreviewRequest | null>(null)
  const [selectedFlagForDossier, setSelectedFlagForDossier] = useState<string | null>(null)
  const [isGlossaryOpen, setIsGlossaryOpen] = useState(false)
  const [isCommandPaletteOpen, setIsCommandPaletteOpen] = useState(false)
  const [allFlags, setAllFlags] = useState<FlagItem[]>([])
  const [isPublicDemo, setIsPublicDemo] = useState(false)

  const handleSelectTab = useCallback((tab: TabId) => {
    setActiveTab(tab)
    const nextPath = `/${tab}`
    if (window.location.pathname !== nextPath) {
      window.history.pushState({}, '', nextPath)
    }
  }, [])

  useEffect(() => {
    // Check if running in public demo mode
    fetch('/health')
      .then((res) => res.json())
      .then((data) => {
        if (data.public_demo) setIsPublicDemo(true)
      })
      .catch(() => {})

    api
      .getMe()
      .then((u) => {
        setUser(u)
        // Load flags for command palette search
        api.getFlags().then((res) => setAllFlags(res.flags || [])).catch(() => {})
      })
      .catch(() => setUser(null))
      .finally(() => setAuthChecked(true))

    const handleUnauthorized = () => {
      setUser(null)
    }
    const handlePop = () => {
      setActiveTab(initialTabFromUrl())
    }
    window.addEventListener('flagatlas-unauthorized', handleUnauthorized)
    window.addEventListener('popstate', handlePop)
    return () => {
      window.removeEventListener('flagatlas-unauthorized', handleUnauthorized)
      window.removeEventListener('popstate', handlePop)
    }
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
      <div className="min-h-screen bg-[#06080F] flex items-center justify-center text-[#8FA0C4] font-mono text-sm bg-graticule">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 rounded-full border-2 border-[#E8B04B] border-t-transparent animate-spin" />
          <span>INITIALIZING ATLAS CONTROL PLANE...</span>
        </div>
      </div>
    )
  }

  if (!user) {
    return (
      <Suspense fallback={<div className="min-h-screen bg-[#06080F]" />}>
        <Login onLoginSuccess={(u) => {
          setUser(u)
          api.getFlags().then((res) => setAllFlags(res.flags || [])).catch(() => {})
        }} />
      </Suspense>
    )
  }

  return (
    <div className="min-h-screen bg-[#06080F] text-[#EAF0FF] flex flex-col font-sans bg-graticule selection:bg-amber-500/30 selection:text-white">
      {/* Public Demo Read-Only Banner */}
      {isPublicDemo && (
        <div className="bg-amber-950/90 border-b border-amber-800/80 text-amber-200 text-xs py-1.5 px-4 text-center font-mono font-medium flex items-center justify-center space-x-2 shadow-inner">
          <span className="w-2 h-2 rounded-full bg-amber-400 animate-pulse"></span>
          <span>PUBLIC DEMO MODE - READ ONLY: State mutations, sandbox execution, and toggle actions are disabled. Data is loaded from seeded snapshot.</span>
        </div>
      )}

      {/* Global Navigation Header */}
      <Navbar
        activeTab={activeTab}
        onSelectTab={handleSelectTab}
        user={user}
        onLogout={handleLogout}
        onOpenActionDrawer={() => {
          setActionRequest(null)
          setIsActionDrawerOpen(true)
        }}
        onOpenGlossary={() => setIsGlossaryOpen(true)}
        onOpenCommandPalette={() => setIsCommandPaletteOpen(true)}
      />

      {/* Main Tab Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">
        <Suspense
          fallback={
            <div className="space-y-4 py-8">
              <Skeleton className="h-10 w-64" />
              <Skeleton className="h-64 w-full" />
            </div>
          }
        >
          {activeTab === 'start' && (
            <StartHere
              onSelectTab={handleSelectTab}
              onStartTour={() => runGuidedTour(handleSelectTab)}
              onOpenGlossary={() => setIsGlossaryOpen(true)}
            />
          )}
          {activeTab === 'inventory' && (
            <Inventory
              onSelectFlag={(name) => setSelectedFlagForDossier(name)}
              onToggleAction={handleOpenActionForFlag}
            />
          )}
          {activeTab === 'flow' && <FlowRoutes />}
          {activeTab === 'attack' && <AttackSurface />}
          {activeTab === 'experiments' && <ExperimentGuard />}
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
        </Suspense>
      </main>

      {/* Command Palette (Ctrl/Cmd+K) */}
      <CommandPalette
        isOpen={isCommandPaletteOpen}
        onClose={() => setIsCommandPaletteOpen(false)}
        onNavigate={(tabId) => handleSelectTab(tabId as TabId)}
        onOpenFlag={(flagName) => {
          setSelectedFlagForDossier(flagName)
          handleSelectTab('inventory')
        }}
        onTriggerSync={async () => {
          try {
            const res = await api.syncCollector()
            alert(`Synced ${res.synced_flags} feature snapshots.`)
          } catch (e: any) {
            alert(`Sync error: ${e.message}`)
          }
        }}
        onOpenActionDrawer={() => {
          setActionRequest(null)
          setIsActionDrawerOpen(true)
        }}
        flags={allFlags.map(f => ({
          name: f.name,
          enabled: Object.values(f.states || {})[0]?.enabled,
          description: f.description
        }))}
      />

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

      {/* Glossary Slide-Over */}
      <GlossaryDrawer
        isOpen={isGlossaryOpen}
        onClose={() => setIsGlossaryOpen(false)}
      />
    </div>
  )
}
export default App

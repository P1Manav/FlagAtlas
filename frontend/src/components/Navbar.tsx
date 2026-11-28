import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import {
  Shield,
  Layers,
  GitFork,
  Radio,
  FileCheck2,
  Cpu,
  Flame,
  Globe2,
  Users2,
  Target,
  FlaskConical,
  RefreshCw,
  LogOut,
  SlidersHorizontal,
  Compass,
  BookOpen,
  AlertTriangle,
} from 'lucide-react'

export type TabId =
  | 'start'
  | 'inventory'
  | 'flow'
  | 'attack'
  | 'experiments'
  | 'timeline'
  | 'leaks'
  | 'policies'
  | 'ai'
  | 'incidents'
  | 'constellation'
  | 'access'
  | 'targeting'
  | 'lab'

interface NavbarProps {
  activeTab: TabId
  onSelectTab: (tab: TabId) => void
  user: { username: string; role: string } | null
  onLogout: () => void
  onOpenActionDrawer: () => void
  onOpenGlossary: () => void
}

export const Navbar: React.FC<NavbarProps> = ({
  activeTab,
  onSelectTab,
  user,
  onLogout,
  onOpenActionDrawer,
  onOpenGlossary,
}) => {
  const [syncing, setSyncing] = useState(false)
  const [selfFlags, setSelfFlags] = useState<Record<string, boolean>>({})
  const [selfFlagsMeta, setSelfFlagsMeta] = useState<{
    last_sync_at: string | null
    stale: boolean
    last_error: string | null
  }>({ last_sync_at: null, stale: false, last_error: null })

  const loadSelfFlags = () => {
    api
      .getSelfFlagsWithMeta()
      .then((meta) => {
        setSelfFlags(meta.flags)
        setSelfFlagsMeta({
          last_sync_at: meta.last_sync_at,
          stale: meta.stale,
          last_error: meta.last_error,
        })
      })
      .catch((err) => {
        setSelfFlagsMeta((prev) => ({
          ...prev,
          stale: true,
          last_error: err?.message || 'Self-flag sync failed',
        }))
      })
  }

  useEffect(() => {
    loadSelfFlags()
    const timer = setInterval(loadSelfFlags, 10000)
    return () => clearInterval(timer)
  }, [])

  const handleSync = async () => {
    setSyncing(true)
    try {
      const res = await api.syncCollector()
      loadSelfFlags()
      alert(`Flagsmith collector synced ${res.synced_flags} feature snapshots.`)
    } catch (err: any) {
      alert(`Collector sync failed: ${err.message}`)
    } finally {
      setSyncing(false)
    }
  }

  const navItems: { id: TabId; label: string; icon: any; flagKey?: string; badge?: string }[] = [
    // Onboarding
    { id: 'start', label: 'Start Here', icon: Compass },
    // P0
    { id: 'inventory', label: 'Inventory', icon: SlidersHorizontal },
    { id: 'flow', label: 'Flow Routes', icon: GitFork, flagKey: 'flagatlas_flow_routes' },
    { id: 'attack', label: 'Attack Surface', icon: Shield, flagKey: 'flagatlas_attack_graph' },
    { id: 'experiments', label: 'Experiment Guard', icon: FlaskConical, flagKey: 'flagatlas_experiment_guard' },
    { id: 'timeline', label: 'Change Timeline', icon: Layers },
    { id: 'leaks', label: 'Leak Radar', icon: Radio, flagKey: 'flagatlas_leak_radar' },
    { id: 'policies', label: 'Policy Board', icon: FileCheck2, flagKey: 'flagatlas_policy_engine' },
    // P1
    { id: 'ai', label: 'AI Copilot', icon: Cpu, flagKey: 'flagatlas_ai_chat' },
    { id: 'incidents', label: 'Incidents', icon: Flame, flagKey: 'flagatlas_incidents' },
    { id: 'constellation', label: 'Constellation Map', icon: Globe2, flagKey: 'flagatlas_constellation_3d' },
    { id: 'access', label: 'Access Graph', icon: Users2, flagKey: 'flagatlas_access_graph' },
    { id: 'targeting', label: 'Targeting', icon: Target, flagKey: 'flagatlas_targeting_check' },
    // P2
    { id: 'lab', label: 'Preview & Lab', icon: FlaskConical, flagKey: 'flagatlas_sandbox_lab' },
  ]

  // Fallback to inventory if the currently active tab's self-flag is toggled off
  useEffect(() => {
    const activeItem = navItems.find((item) => item.id === activeTab)
    if (activeItem?.flagKey && selfFlags[activeItem.flagKey] === false) {
      onSelectTab('inventory')
    }
  }, [selfFlags, activeTab, onSelectTab])

  const visibleNavItems = navItems.filter((item) => {
    if (!item.flagKey) return true
    return selfFlags[item.flagKey] !== false
  })

  return (
    <header className="bg-slate-900 border-b border-slate-800 sticky top-0 z-40">
      {/* Top Bar: Brand, Status, Actions, User */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="w-9 h-9 rounded-lg bg-gradient-to-tr from-cyan-600 to-indigo-600 flex items-center justify-center shadow-lg shadow-cyan-950">
            <Shield className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="text-lg font-bold tracking-tight text-white font-mono">FlagAtlas</span>
              <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-cyan-950 text-cyan-300 border border-cyan-800 font-mono">
                TOGGLE WARS
              </span>
            </div>
            <p className="text-[11px] text-slate-400">Security & Operational Control Plane for Flagsmith</p>
          </div>
        </div>

        {/* Center Indicators */}
        <div className="hidden xl:flex items-center space-x-2 text-xs">
          <span className="px-2.5 py-1 rounded bg-slate-950 border border-slate-800 text-slate-400 flex items-center space-x-1.5">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            <span>OSS Flagsmith v2.x</span>
          </span>
          <span className="px-2.5 py-1 rounded bg-slate-950 border border-slate-800 text-slate-400">
            Ledger: <strong className="text-cyan-400">SHA-256</strong>
          </span>
          {selfFlagsMeta.stale ? (
            <span
              title={selfFlagsMeta.last_error || 'Self-flag sync is stale'}
              className="px-2.5 py-1 rounded bg-amber-950/70 border border-amber-800 text-amber-300 flex items-center space-x-1"
            >
              <AlertTriangle className="w-3.5 h-3.5" />
              <span>Self-Flags Stale</span>
            </span>
          ) : (
            <span className="px-2.5 py-1 rounded bg-slate-950 border border-slate-800 text-slate-400">
              Self-Flags:{' '}
              <strong className="text-emerald-400">
                {selfFlagsMeta.last_sync_at
                  ? new Date(selfFlagsMeta.last_sync_at).toLocaleTimeString()
                  : 'Active'}
              </strong>
            </span>
          )}
        </div>

        {/* Action button & User controls */}
        <div className="flex items-center space-x-2.5">
          <button
            onClick={onOpenGlossary}
            title="Open Flagsmith & FlagAtlas Glossary"
            className="px-2.5 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold border border-slate-700 flex items-center space-x-1 transition"
          >
            <BookOpen className="w-3.5 h-3.5 text-cyan-400" />
            <span className="hidden sm:inline">Glossary</span>
          </button>

          <button
            id="btn-action-service"
            onClick={onOpenActionDrawer}
            className="px-3 py-1.5 bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white text-xs font-semibold rounded-md shadow-md shadow-cyan-950 transition flex items-center space-x-1.5"
          >
            <Shield className="w-3.5 h-3.5" />
            <span>Action Service</span>
          </button>

          <button
            onClick={handleSync}
            disabled={syncing}
            title="Poll Flagsmith API for latest flag snapshots"
            className="p-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 transition"
          >
            <RefreshCw className={`w-4 h-4 ${syncing ? 'animate-spin text-cyan-400' : ''}`} />
          </button>

          {user && (
            <div className="flex items-center space-x-2 pl-2 border-l border-slate-800">
              <span className="text-xs font-mono text-slate-300 px-2 py-1 rounded bg-slate-950 border border-slate-800">
                {user.username}
              </span>
              <button
                onClick={onLogout}
                title="Logout"
                className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-rose-400 transition"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Navigation Tabs Bar */}
      <nav className="border-t border-slate-800 bg-slate-950/60 overflow-x-auto scrollbar-none">
        <div className="max-w-7xl mx-auto px-4 flex space-x-1">
          {visibleNavItems.map((item) => {
            const Icon = item.icon
            const isActive = activeTab === item.id

            return (
              <button
                key={item.id}
                id={`nav-tab-${item.id}`}
                onClick={() => onSelectTab(item.id)}
                className={`flex items-center space-x-2 px-3 py-2.5 text-xs font-medium border-b-2 transition whitespace-nowrap ${
                  isActive
                    ? 'border-cyan-400 text-cyan-400 bg-slate-900/60'
                    : 'border-transparent text-slate-400 hover:text-slate-200 hover:border-slate-700'
                }`}
              >
                <Icon className={`w-3.5 h-3.5 ${isActive ? 'text-cyan-400' : 'text-slate-500'}`} />
                <span>{item.label}</span>
              </button>
            )
          })}
        </div>
      </nav>
    </header>
  )
}

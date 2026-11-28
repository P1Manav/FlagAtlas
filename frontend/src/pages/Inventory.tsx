import React, { useEffect, useState, useMemo } from 'react'
import { api } from '../api/client'
import type { FlagItem } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { GlassPanel, Stat, RiskBadge, MonoLabel, EmptyState, Skeleton } from '../ui'
import {
  Search,
  Filter,
  ShieldAlert,
  UserX,
  Sliders,
  ExternalLink,
  Tag,
  AlertTriangle,
  RefreshCw,
  Layers,
  ChevronRight,
  Clock,
  CheckCircle2,
} from 'lucide-react'

interface InventoryProps {
  onSelectFlag: (flagName: string) => void
  onToggleAction: (flagName: string, env: string, targetEnabled: boolean) => void
}

export const Inventory: React.FC<InventoryProps> = ({ onSelectFlag, onToggleAction }) => {
  const [flags, setFlags] = useState<FlagItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Filters & Table Controls
  const [search, setSearch] = useState('')
  const [envFilter, setEnvFilter] = useState<'all' | 'development' | 'staging' | 'production'>('all')
  const [riskFilter, setRiskFilter] = useState<string>('all')
  const [onlyOwnerless, setOnlyOwnerless] = useState(false)
  const [isCompact, setIsCompact] = useState(false)

  const loadFlags = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.getFlags()
      setFlags(res.flags || [])
    } catch (err: any) {
      setError(err.message || 'Failed to load feature flag inventory')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadFlags()
  }, [])

  // Metrics for Top Bento
  const metrics = useMemo(() => {
    const total = flags.length
    const criticalCount = flags.filter((f) => f.risk_level === 'critical' || f.risk_level === 'high').length
    const ownerlessCount = flags.filter((f) => f.is_ownerless || (f.owners || []).length === 0).length
    const staleCount = flags.filter((f) => (f.stale_days || 0) > 30).length
    return { total, criticalCount, ownerlessCount, staleCount }
  }, [flags])

  const filteredFlags = flags.filter((f) => {
    // Search
    const term = search.toLowerCase()
    const matchesSearch =
      f.name.toLowerCase().includes(term) ||
      (f.description || '').toLowerCase().includes(term) ||
      (f.tags || []).some((t) => t.toLowerCase().includes(term)) ||
      (f.owners || []).some((o) => o.toLowerCase().includes(term))
    if (!matchesSearch) return false

    // Risk filter
    if (riskFilter !== 'all' && f.risk_level !== riskFilter) return false

    // Ownerless filter
    if (onlyOwnerless && !f.is_ownerless && (f.owners || []).length > 0) return false

    // Env filter
    if (envFilter !== 'all') {
      const state = f.states?.[envFilter]
      if (!state) return false
    }

    return true
  })

  return (
    <div className="space-y-6">
      {/* Top Controls Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="AUDIT & CATALOG" coordinate="INV-001 / REGISTRY" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#EAF0FF] flex items-center space-x-2.5 mt-1">
            <Sliders className="w-7 h-7 text-cyan-400" />
            <span>Feature Flag Inventory</span>
          </h1>
          <p className="text-xs font-mono text-[#8FA0C4] mt-1">
            Complete inventory synchronized from Flagsmith OSS. Governed with hash-chained Action Service.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="inventory" />
          <button
            onClick={loadFlags}
            className="px-3.5 py-1.5 bg-[#0B1020] hover:bg-[#111833] text-slate-200 text-xs font-mono rounded-xl border border-white/10 flex items-center space-x-1.5 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Sync Flags</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3.5 bg-rose-500/10 border border-rose-500/20 rounded-2xl text-rose-300 text-xs font-mono flex items-start gap-2.5">
          <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
          <div className="flex-1 min-w-0">
            <span className="font-semibold text-rose-200">Flagsmith Unreachable:</span> {error}.
            {" "}Verify that Flagsmith is operational and reachable, or run demo scenarios to populate local state.
          </div>
        </div>
      )}

      {/* Summary Bento Top Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Stat
          title="Total Features"
          value={metrics.total}
          subtitle="Managed in Flagsmith"
          icon="target"
        />
        <Stat
          title="High & Critical Risk"
          value={metrics.criticalCount}
          subtitle="Requires strict policy"
          icon="shield"
          trend={metrics.criticalCount > 0 ? 'down' : 'up'}
          change={metrics.criticalCount > 0 ? 'Review Needed' : 'Nominal'}
        />
        <Stat
          title="Ownerless Flags"
          value={metrics.ownerlessCount}
          subtitle="Unassigned governance"
          icon="bell"
          trend={metrics.ownerlessCount > 0 ? 'down' : 'up'}
          change={metrics.ownerlessCount > 0 ? 'Actionable' : 'Assigned'}
        />
        <Stat
          title="Stale Features"
          value={metrics.staleCount}
          subtitle="Unchanged > 30 days"
          icon="clock"
        />
      </div>

      {/* Filter and Search Bar */}
      <GlassPanel className="p-4 border-white/8 bg-[#06080F]/80 flex flex-wrap items-center justify-between gap-4">
        {/* Search */}
        <div className="relative flex-1 min-w-[240px] max-w-md">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter flags by name, owner, tag, or description..."
            className="w-full pl-9 pr-3 py-1.5 text-xs font-mono bg-[#0B1020] border border-white/10 rounded-xl text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-amber-500/50"
          />
        </div>

        {/* Quick Filter Pills */}
        <div className="flex flex-wrap items-center gap-2">
          {/* Risk Pill Selectors */}
          <div className="flex items-center gap-1 p-1 rounded-xl bg-[#0B1020] border border-white/10 text-xs font-mono">
            {['all', 'critical', 'high', 'medium', 'low'].map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => setRiskFilter(r)}
                className={`px-2.5 py-1 rounded-lg capitalize transition-colors ${
                  riskFilter === r
                    ? 'bg-[#111833] text-[#E8B04B] border border-amber-500/30 font-semibold'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                {r}
              </button>
            ))}
          </div>

          {/* Ownerless Toggle Button */}
          <button
            type="button"
            onClick={() => setOnlyOwnerless(!onlyOwnerless)}
            className={`px-3 py-1.5 rounded-xl text-xs font-mono border transition-colors flex items-center gap-1.5 ${
              onlyOwnerless
                ? 'bg-amber-500/20 text-[#E8B04B] border-amber-500/40 font-semibold'
                : 'bg-[#0B1020] text-slate-400 border-white/10 hover:text-white'
            }`}
          >
            <UserX className="w-3.5 h-3.5" />
            <span>Ownerless Only</span>
          </button>

          {/* Table Density Toggle */}
          <button
            type="button"
            onClick={() => setIsCompact(!isCompact)}
            className="px-2.5 py-1.5 rounded-xl bg-[#0B1020] hover:bg-[#111833] text-slate-400 hover:text-white text-xs font-mono border border-white/10"
          >
            {isCompact ? 'Comfortable' : 'Compact'}
          </button>
        </div>
      </GlassPanel>

      {/* Flags Table */}
      <GlassPanel className="overflow-hidden border-white/8 shadow-2xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm border-collapse">
            <thead className="bg-[#06080F]/90 text-[11px] font-mono font-semibold text-[#8FA0C4] uppercase tracking-wider border-b border-white/8 sticky top-0 z-10 backdrop-blur-md">
              <tr>
                <th className="py-3 px-4">Feature Flag Name</th>
                <th className="py-3 px-4">Risk & Governance</th>
                <th className="py-3 px-4">Tags & Ownership</th>
                <th className="py-3 px-4 text-center">Development</th>
                <th className="py-3 px-4 text-center">Staging</th>
                <th className="py-3 px-4 text-center">Production</th>
                <th className="py-3 px-4 text-right">Dossier</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5 font-sans">
              {loading ? (
                <tr>
                  <td colSpan={7} className="text-center py-16 text-slate-500 font-mono text-xs">
                    Synchronizing Flagsmith snapshots...
                  </td>
                </tr>
              ) : filteredFlags.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-12">
                    <EmptyState
                      title="No flags match filters"
                      description="Try clearing search query or toggling risk filters."
                      icon="magnifier"
                    />
                  </td>
                </tr>
              ) : (
                filteredFlags.map((flag) => {
                  const isOwnerless = flag.is_ownerless || (flag.owners || []).length === 0
                  const py = isCompact ? 'py-2 px-4' : 'py-3.5 px-4'

                  return (
                    <tr
                      key={flag.name}
                      data-testid={`flag-row-${flag.name}`}
                      className="hover:bg-white/5 transition-colors cursor-pointer group"
                      onClick={() => onSelectFlag(flag.name)}
                    >
                      {/* Name & Description */}
                      <td className={py}>
                        <div className="font-mono font-semibold text-[#EAF0FF] group-hover:text-cyan-300 transition-colors flex items-center space-x-1.5">
                          <span>{flag.name}</span>
                        </div>
                        {flag.description && (
                          <div className="text-[11px] text-slate-400 line-clamp-1 max-w-sm mt-0.5 font-sans">
                            {flag.description}
                          </div>
                        )}
                      </td>

                      {/* Risk & Governance Badges */}
                      <td className={py}>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <RiskBadge level={flag.risk_level || 'low'} score={flag.risk_score} />
                          {isOwnerless && (
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-amber-500/10 text-[#E8B04B] border border-amber-500/20 flex items-center gap-1">
                              <UserX className="w-3 h-3" />
                              <span>Ownerless</span>
                            </span>
                          )}
                        </div>
                      </td>

                      {/* Tags & Owners */}
                      <td className={py}>
                        <div className="flex flex-wrap items-center gap-1.5">
                          {(flag.tags || []).map((t) => (
                            <span
                              key={t}
                              className="px-2 py-0.5 rounded text-[10px] bg-[#06080F] text-slate-300 border border-white/10 font-mono"
                            >
                              {t}
                            </span>
                          ))}
                          {(flag.owners || []).length > 0 ? (
                            <span className="text-xs text-slate-400 font-mono">
                              @{flag.owners.join(', @')}
                            </span>
                          ) : (
                            <span className="text-xs text-slate-500 italic font-mono">Unassigned</span>
                          )}
                        </div>
                      </td>

                      {/* Development Switch */}
                      <td className={`${py} text-center`} onClick={(e) => e.stopPropagation()}>
                        <button
                          onClick={() =>
                            onToggleAction(
                              flag.name,
                              'development',
                              !flag.states?.['development']?.enabled
                            )
                          }
                          className={`px-2.5 py-1 rounded-lg text-xs font-mono font-semibold border transition-all ${
                            flag.states?.['development']?.enabled
                              ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30 hover:bg-emerald-500/20'
                              : 'bg-white/5 text-slate-500 border-white/5 hover:bg-white/10 hover:text-slate-300'
                          }`}
                        >
                          {flag.states?.['development']?.enabled ? 'ON' : 'OFF'}
                        </button>
                      </td>

                      {/* Staging Switch */}
                      <td className={`${py} text-center`} onClick={(e) => e.stopPropagation()}>
                        <button
                          onClick={() =>
                            onToggleAction(
                              flag.name,
                              'staging',
                              !flag.states?.['staging']?.enabled
                            )
                          }
                          className={`px-2.5 py-1 rounded-lg text-xs font-mono font-semibold border transition-all ${
                            flag.states?.['staging']?.enabled
                              ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30 hover:bg-emerald-500/20'
                              : 'bg-white/5 text-slate-500 border-white/5 hover:bg-white/10 hover:text-slate-300'
                          }`}
                        >
                          {flag.states?.['staging']?.enabled ? 'ON' : 'OFF'}
                        </button>
                      </td>

                      {/* Production Switch */}
                      <td className={`${py} text-center`} onClick={(e) => e.stopPropagation()}>
                        <button
                          onClick={() =>
                            onToggleAction(
                              flag.name,
                              'production',
                              !flag.states?.['production']?.enabled
                            )
                          }
                          className={`px-2.5 py-1 rounded-lg text-xs font-mono font-semibold border transition-all ${
                            flag.states?.['production']?.enabled
                              ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30 hover:bg-emerald-500/20'
                              : 'bg-white/5 text-slate-500 border-white/5 hover:bg-white/10 hover:text-slate-300'
                          }`}
                        >
                          {flag.states?.['production']?.enabled ? 'ON' : 'OFF'}
                        </button>
                      </td>

                      {/* Dossier Link */}
                      <td className={`${py} text-right`}>
                        <span className="text-xs font-mono text-cyan-400 group-hover:underline flex items-center justify-end gap-1">
                          <span>Evidence</span>
                          <ChevronRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
                        </span>
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
      </GlassPanel>
    </div>
  )
}

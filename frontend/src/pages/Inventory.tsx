import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { FlagItem } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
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
} from 'lucide-react'

interface InventoryProps {
  onSelectFlag: (flagName: string) => void
  onToggleAction: (flagName: string, env: string, targetEnabled: boolean) => void
}

export const Inventory: React.FC<InventoryProps> = ({ onSelectFlag, onToggleAction }) => {
  const [flags, setFlags] = useState<FlagItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Filters
  const [search, setSearch] = useState('')
  const [envFilter, setEnvFilter] = useState<'all' | 'development' | 'staging' | 'production'>('all')
  const [riskFilter, setRiskFilter] = useState<string>('all')
  const [onlyOwnerless, setOnlyOwnerless] = useState(false)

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
    if (onlyOwnerless && (!f.is_ownerless && (f.owners || []).length > 0)) return false

    // Env filter
    if (envFilter !== 'all') {
      const state = f.states?.[envFilter]
      if (!state) return false
    }

    return true
  })

  const getRiskBadge = (level?: string) => {
    switch (level) {
      case 'critical':
        return 'bg-rose-950 text-rose-300 border-rose-800'
      case 'high':
        return 'bg-orange-950 text-orange-300 border-orange-800'
      case 'medium':
        return 'bg-amber-950 text-amber-300 border-amber-800'
      default:
        return 'bg-emerald-950 text-emerald-300 border-emerald-800'
    }
  }

  return (
    <div className="space-y-6">
      {/* Top Controls Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <Sliders className="w-6 h-6 text-cyan-400" />
            <span>Feature Flag Inventory</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Complete inventory synchronized from Flagsmith OSS. Governed with hash-chained Action Service.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="inventory" />
          <button
            onClick={loadFlags}
            className="self-start md:self-auto px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Refresh Inventory</span>
          </button>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="bg-slate-900 p-4 rounded-xl border border-slate-800 grid grid-cols-1 md:grid-cols-4 gap-4">
        {/* Search Input */}
        <div className="relative md:col-span-2">
          <Search className="w-4 h-4 text-slate-500 absolute left-3 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by flag name, tag, owner, or description..."
            className="w-full pl-9 pr-3 py-2 bg-slate-950 border border-slate-700 rounded-md text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500"
          />
        </div>

        {/* Environment Filter */}
        <div>
          <select
            value={envFilter}
            onChange={(e: any) => setEnvFilter(e.target.value)}
            className="w-full px-3 py-2 bg-slate-950 border border-slate-700 rounded-md text-sm text-slate-100 focus:outline-none focus:border-cyan-500"
          >
            <option value="all">All Environments</option>
            <option value="development">Development Only</option>
            <option value="staging">Staging Only</option>
            <option value="production">Production Only</option>
          </select>
        </div>

        {/* Risk Level Filter */}
        <div>
          <select
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value)}
            className="w-full px-3 py-2 bg-slate-950 border border-slate-700 rounded-md text-sm text-slate-100 focus:outline-none focus:border-cyan-500"
          >
            <option value="all">All Risk Levels</option>
            <option value="critical">Critical Risk</option>
            <option value="high">High Risk</option>
            <option value="medium">Medium Risk</option>
            <option value="low">Low Risk</option>
          </select>
        </div>
      </div>

      {/* Quick Summary Pill Row */}
      <div className="flex items-center space-x-3 text-xs">
        <span className="text-slate-400">Total Flags: <strong className="text-white">{flags.length}</strong></span>
        <span className="text-slate-600">•</span>
        <button
          onClick={() => setOnlyOwnerless(!onlyOwnerless)}
          className={`px-2.5 py-1 rounded-full border text-xs font-semibold flex items-center space-x-1 transition ${
            onlyOwnerless
              ? 'bg-amber-950 text-amber-300 border-amber-700'
              : 'bg-slate-900 text-slate-400 border-slate-800 hover:border-slate-700'
          }`}
        >
          <UserX className="w-3.5 h-3.5" />
          <span>Filter Ownerless Only ({flags.filter((f) => f.is_ownerless || (f.owners || []).length === 0).length})</span>
        </button>
      </div>

      {/* Error display */}
      {error && (
        <div className="p-4 bg-rose-950/80 border border-rose-800 rounded-lg text-rose-200 text-sm flex items-center space-x-2">
          <AlertTriangle className="w-5 h-5 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Flags Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden shadow-xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-950/80 text-xs font-semibold text-slate-400 uppercase tracking-wider border-b border-slate-800">
              <tr>
                <th className="py-3 px-4">Flag / Feature Name</th>
                <th className="py-3 px-4">Risk & Governance</th>
                <th className="py-3 px-4">Tags & Owners</th>
                <th className="py-3 px-4 text-center">Development</th>
                <th className="py-3 px-4 text-center">Staging</th>
                <th className="py-3 px-4 text-center">Production</th>
                <th className="py-3 px-4 text-right">Dossier</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 text-slate-300 font-normal">
              {loading ? (
                <tr>
                  <td colSpan={7} className="text-center py-12 text-slate-500">
                    Loading Flagsmith snapshots...
                  </td>
                </tr>
              ) : filteredFlags.length === 0 ? (
                <tr>
                  <td colSpan={7} className="text-center py-12 text-slate-500">
                    No feature flags match current filters.
                  </td>
                </tr>
              ) : (
                filteredFlags.map((flag) => {
                  const isOwnerless = flag.is_ownerless || (flag.owners || []).length === 0
                  return (
                    <tr
                      key={flag.name}
                      data-testid={`flag-row-${flag.name}`}
                      className="hover:bg-slate-800/50 transition cursor-pointer group"
                      onClick={() => onSelectFlag(flag.name)}
                    >
                      {/* Name & Description */}
                      <td className="py-3 px-4">
                        <div className="font-mono font-semibold text-white group-hover:text-cyan-400 transition flex items-center space-x-1.5">
                          <span>{flag.name}</span>
                        </div>
                        {flag.description && (
                          <div className="text-xs text-slate-500 line-clamp-1 max-w-sm mt-0.5">
                            {flag.description}
                          </div>
                        )}
                      </td>

                      {/* Risk & Governance Badges */}
                      <td className="py-3 px-4">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase border ${getRiskBadge(
                              flag.risk_level
                            )}`}
                          >
                            {flag.risk_level || 'low'}
                          </span>
                          {isOwnerless && (
                            <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-amber-950/80 text-amber-300 border border-amber-800 flex items-center space-x-1">
                              <UserX className="w-3 h-3" />
                              <span>Ownerless</span>
                            </span>
                          )}
                        </div>
                      </td>

                      {/* Tags & Owners */}
                      <td className="py-3 px-4">
                        <div className="flex flex-wrap items-center gap-1">
                          {(flag.tags || []).map((t) => (
                            <span
                              key={t}
                              className="px-1.5 py-0.5 rounded text-[10px] bg-slate-800 text-slate-400 border border-slate-700 font-mono"
                            >
                              {t}
                            </span>
                          ))}
                          {(flag.owners || []).length > 0 ? (
                            <span className="text-[11px] text-slate-400">
                              @{flag.owners.join(', @')}
                            </span>
                          ) : (
                            <span className="text-[11px] text-slate-600 italic">No owner</span>
                          )}
                        </div>
                      </td>

                      {/* Development Switch */}
                      <td
                        className="py-3 px-4 text-center"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          onClick={() =>
                            onToggleAction(
                              flag.name,
                              'development',
                              !flag.states?.['development']?.enabled
                            )
                          }
                          className={`px-2 py-1 rounded text-xs font-semibold font-mono border transition ${
                            flag.states?.['development']?.enabled
                              ? 'bg-emerald-950 text-emerald-400 border-emerald-800 hover:bg-emerald-900'
                              : 'bg-slate-950 text-slate-500 border-slate-800 hover:bg-slate-800'
                          }`}
                        >
                          {flag.states?.['development']?.enabled ? 'ON' : 'OFF'}
                        </button>
                      </td>

                      {/* Staging Switch */}
                      <td
                        className="py-3 px-4 text-center"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          onClick={() =>
                            onToggleAction(
                              flag.name,
                              'staging',
                              !flag.states?.['staging']?.enabled
                            )
                          }
                          className={`px-2 py-1 rounded text-xs font-semibold font-mono border transition ${
                            flag.states?.['staging']?.enabled
                              ? 'bg-emerald-950 text-emerald-400 border-emerald-800 hover:bg-emerald-900'
                              : 'bg-slate-950 text-slate-500 border-slate-800 hover:bg-slate-800'
                          }`}
                        >
                          {flag.states?.['staging']?.enabled ? 'ON' : 'OFF'}
                        </button>
                      </td>

                      {/* Production Switch */}
                      <td
                        className="py-3 px-4 text-center"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          onClick={() =>
                            onToggleAction(
                              flag.name,
                              'production',
                              !flag.states?.['production']?.enabled
                            )
                          }
                          className={`px-2 py-1 rounded text-xs font-semibold font-mono border transition ${
                            flag.states?.['production']?.enabled
                              ? 'bg-emerald-950 text-emerald-400 border-emerald-800 hover:bg-emerald-900'
                              : 'bg-slate-950 text-slate-500 border-slate-800 hover:bg-slate-800'
                          }`}
                        >
                          {flag.states?.['production']?.enabled ? 'ON' : 'OFF'}
                        </button>
                      </td>

                      {/* View Dossier Button */}
                      <td className="py-3 px-4 text-right">
                        <button
                          data-testid={`flag-dossier-${flag.name}`}
                          onClick={(e) => {
                            e.stopPropagation()
                            onSelectFlag(flag.name)
                          }}
                          className="p-1 rounded text-slate-400 hover:text-cyan-400 hover:bg-slate-800 transition"
                        >
                          <ExternalLink className="w-4 h-4" />
                        </button>
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

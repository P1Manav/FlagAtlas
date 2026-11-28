import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { GlassPanel, MonoLabel } from '../ui'
import {
  Users2,
  KeyRound,
  ShieldAlert,
  AlertTriangle,
  Info,
  Clock,
  UserCheck,
  CheckCircle2,
  RefreshCw,
} from 'lucide-react'

export const AccessGraph: React.FC = () => {
  const [data, setData] = useState<{
    users: any[]
    groups: any[]
    keys: any[]
    edges: any[]
    oss_limitations: string[]
    data_source?: string
    message?: string
  } | null>(null)
  const [loading, setLoading] = useState(true)

  const loadAccess = async () => {
    setLoading(true)
    try {
      const res = await api.getAccessGraph()
      setData(res)
    } catch (err: any) {
      console.error('Failed to load access graph:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAccess()
  }, [])

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="PERMISSIONS & IDENTITY" coordinate="AUTH-009 / MASTER-KEYS" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#EAF0FF] flex items-center space-x-2.5 mt-1">
            <Users2 className="w-7 h-7 text-cyan-400" />
            <span>Access, Roles & Master Key Governance</span>
          </h1>
          <p className="text-sm text-slate-400 font-sans mt-1">
            Real user accounts, role bindings, and master API credentials audited from Flagsmith Admin API.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="access" />
          <button
            onClick={loadAccess}
            className="self-start md:self-auto px-3.5 py-1.5 bg-[#0B1020] hover:bg-[#111833] text-[#EAF0FF] text-xs font-mono font-semibold rounded-xl border border-white/10 flex items-center space-x-2 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Audit Access API</span>
          </button>
        </div>
      </div>

      {/* Honest OSS Flagsmith Limitations Notice */}
      <GlassPanel className="p-5 border-indigo-500/30 bg-indigo-950/20 space-y-2.5 text-xs">
        <div className="flex items-center space-x-2 text-indigo-400 font-mono font-bold uppercase tracking-wider">
          <Info className="w-4 h-4" />
          <span>OSS Flagsmith Architecture & Governance Reality</span>
        </div>
        <p className="text-slate-300 leading-relaxed font-sans">
          In open-source self-hosted Flagsmith:
        </p>
        <ul className="list-disc list-inside text-slate-400 space-y-1 font-sans">
          <li>
            <strong>Single Project:</strong> Flagsmith OSS is scoped to a single organization project without cross-tenant isolation.
          </li>
          <li>
            <strong>Key Usage Timestamps:</strong> Flagsmith OSS does not log <code className="text-cyan-300 font-mono">last_used</code> timestamps for Server/Client keys. FlagAtlas reports these honestly as <code className="text-[#E8B04B] font-mono">null</code> rather than fabricating access dates.
          </li>
          <li>
            <strong>Change Requests & Audit Log:</strong> Native RBAC change approval workflows are enterprise-only in Flagsmith. FlagAtlas fills this gap via its external cryptographic Action Service and immutable SQLite ledger.
          </li>
        </ul>
      </GlassPanel>

      {/* Three Columns: Users, Groups, API Keys */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Column 1: Users */}
        <GlassPanel className="p-4 space-y-3">
          <h2 className="text-xs font-mono font-bold uppercase text-cyan-400 flex items-center space-x-1.5 pb-2 border-b border-white/8">
            <UserCheck className="w-4 h-4" />
            <span>Audited Users ({data?.users?.length || 0})</span>
          </h2>
          <div className="space-y-2">
            {!data?.users || data.users.length === 0 ? (
              <div className="p-3 bg-[#06080F] rounded-lg border border-white/5 text-xs text-slate-500 italic font-mono">
                {data?.message || 'Flagsmith Admin API unavailable; no user accounts could be retrieved.'}
              </div>
            ) : (
              data.users.map((u: any, idx: number) => (
                <div
                  key={idx}
                  className="p-3 bg-[#06080F] rounded-lg border border-white/5 text-xs space-y-1"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-white">{u.email || u.username}</span>
                    {u.role === 'ADMIN' && (
                      <span className="px-1.5 py-0.5 rounded bg-purple-950 text-purple-300 border border-purple-800 text-[10px] font-bold font-mono">
                        ADMIN
                      </span>
                    )}
                  </div>
                  {u.is_over_privileged && (
                    <span className="px-1.5 py-0.5 rounded bg-amber-950 text-amber-300 border border-amber-800 text-[10px] font-bold block mt-1 font-mono">
                      Over-Privileged Role
                    </span>
                  )}
                </div>
              ))
            )}
          </div>
        </GlassPanel>

        {/* Column 2: User Groups */}
        <GlassPanel className="p-4 space-y-3">
          <h2 className="text-xs font-mono font-bold uppercase text-indigo-400 flex items-center space-x-1.5 pb-2 border-b border-white/8">
            <Users2 className="w-4 h-4" />
            <span>Permission Groups ({data?.groups?.length || 0})</span>
          </h2>
          <div className="space-y-2">
            {!data?.groups || data.groups.length === 0 ? (
              <div className="p-3 bg-[#06080F] rounded-lg border border-white/5 text-xs text-slate-500 italic font-mono">
                No custom RBAC groups configured in Flagsmith.
              </div>
            ) : (
              data.groups.map((g: any, idx: number) => (
                <div
                  key={idx}
                  className="p-3 bg-[#06080F] rounded-lg border border-white/5 text-xs space-y-1"
                >
                  <div className="font-bold text-white">{g.name}</div>
                  <div className="text-[11px] text-slate-400 font-mono">
                    Members: {g.member_count ?? 'N/A'} • Role: {g.role || 'Member'}
                  </div>
                </div>
              ))
            )}
          </div>
        </GlassPanel>

        {/* Column 3: Master & Server API Keys */}
        <GlassPanel className="p-4 space-y-3">
          <h2 className="text-xs font-mono font-bold uppercase text-[#E8B04B] flex items-center space-x-1.5 pb-2 border-b border-white/8">
            <KeyRound className="w-4 h-4" />
            <span>API Master Keys ({data?.keys?.length || 0})</span>
          </h2>
          <div className="space-y-2">
            {!data?.keys || data.keys.length === 0 ? (
              <div className="p-3 bg-[#06080F] rounded-lg border border-white/5 text-xs text-slate-500 italic font-mono">
                No Master API keys audited.
              </div>
            ) : (
              data.keys.map((k: any, idx: number) => (
                <div
                  key={idx}
                  className="p-3 bg-[#06080F] rounded-lg border border-white/5 text-xs space-y-1.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-white text-[11px]">{k.name || k.prefix}</span>
                    {k.is_stale && (
                      <span className="px-1.5 py-0.5 rounded bg-rose-950 text-rose-300 border border-rose-800 text-[10px] font-bold font-mono">
                        Stale (&gt;90d)
                      </span>
                    )}
                  </div>
                  <div className="text-[10px] text-slate-400 font-mono">
                    Created: {k.created_date ? new Date(k.created_date).toLocaleDateString() : 'N/A'}
                  </div>
                  <div className="text-[10px] text-slate-500 font-mono">
                    Last Used:{' '}
                    <span className="text-slate-400 italic">null (Flagsmith OSS limitation)</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </GlassPanel>
      </div>
    </div>
  )
}

import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { AttackSurfaceResponse } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import {
  ShieldAlert,
  AlertTriangle,
  FileCode,
  Globe,
  Lock,
  Layers,
  CheckCircle2,
  RefreshCw,
  Terminal,
} from 'lucide-react'

export const AttackSurface: React.FC = () => {
  const [data, setData] = useState<AttackSurfaceResponse | null>(null)
  const [loading, setLoading] = useState(true)

  const loadAttackSurface = async () => {
    setLoading(true)
    try {
      const res = await api.getAttackSurface()
      setData(res)
    } catch (err: any) {
      console.error('Failed to load attack surface:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAttackSurface()
  }, [])

  const flags = data?.nodes.filter((n) => n.type === 'flag') || []
  const files = data?.nodes.filter((n) => n.type === 'file') || []
  const endpoints = data?.nodes.filter((n) => n.type === 'endpoint') || []

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <ShieldAlert className="w-6 h-6 text-rose-500" />
            <span>Attack Surface & Endpoint Correlation</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Correlates flags, source files, and endpoints with live probes. Pinpoints UI-hidden vs API-open vulnerabilities.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="attack" />
          <button
            onClick={loadAttackSurface}
            className="self-start md:self-auto px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Rerun Live Security Probes</span>
          </button>
        </div>
      </div>

      {/* Critical Flaws Callout (Hero Demo Section) */}
      <div className="space-y-3">
        <h2 className="text-sm font-semibold text-rose-400 uppercase tracking-wider flex items-center space-x-1.5">
          <AlertTriangle className="w-4 h-4" />
          <span>Detected High-Risk Architectural Flaws</span>
        </h2>

        {data?.critical_flaws && data.critical_flaws.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.critical_flaws.map((flaw) => (
              <div
                key={flaw.id}
                className="bg-slate-900 border-2 border-rose-800/80 rounded-xl p-5 shadow-2xl space-y-3"
              >
                <div className="flex items-center justify-between">
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-rose-950 text-rose-300 border border-rose-800">
                    {flaw.severity} FLAW
                  </span>
                  <span className="text-xs font-mono text-cyan-300 bg-slate-950 px-2 py-0.5 rounded border border-slate-800">
                    Endpoint: {flaw.endpoint}
                  </span>
                </div>

                <h3 className="text-base font-bold text-white">{flaw.title}</h3>
                <p className="text-xs text-slate-300 leading-relaxed">{flaw.description}</p>

                {/* Live Probe Result Box */}
                <div className="p-3 bg-slate-950 rounded-lg border border-slate-800 flex items-center justify-between text-xs font-mono">
                  <span className="text-slate-400">Live Probe Result:</span>
                  <span className="px-2 py-0.5 rounded bg-rose-950/80 text-rose-300 border border-rose-700 font-bold">
                    {flaw.live_probe_status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-4 bg-emerald-950/30 border border-emerald-900 rounded-lg text-emerald-300 text-xs">
            <CheckCircle2 className="w-4 h-4 inline mr-1" />
            <span>No critical bypass flaws currently detected in live probes.</span>
          </div>
        )}
      </div>

      {/* Multi-Tier Graph Representation */}
      <div className="bg-slate-900 rounded-xl border border-slate-800 p-5 shadow-xl">
        <h2 className="text-sm font-semibold text-slate-300 uppercase tracking-wider mb-4">
          Three-Tier Attack Graph (Flags → Source Code → Exposed Endpoints)
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* Column 1: Feature Flags */}
          <div className="space-y-3">
            <div className="text-xs font-bold uppercase text-cyan-400 flex items-center space-x-1.5 pb-2 border-b border-slate-800">
              <Layers className="w-4 h-4" />
              <span>Feature Flags ({flags.length})</span>
            </div>
            <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
              {flags.map((f) => (
                <div
                  key={f.id}
                  className="p-2.5 bg-slate-950 rounded border border-slate-800 text-xs font-mono hover:border-cyan-500 transition"
                >
                  <div className="font-semibold text-white truncate">{f.label}</div>
                  <div className="text-[10px] text-slate-500 uppercase mt-0.5">{f.category || 'gate'}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Column 2: Source Files */}
          <div className="space-y-3">
            <div className="text-xs font-bold uppercase text-indigo-400 flex items-center space-x-1.5 pb-2 border-b border-slate-800">
              <FileCode className="w-4 h-4" />
              <span>Scanned Source Files ({files.length})</span>
            </div>
            <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
              {files.map((file) => (
                <div
                  key={file.id}
                  className="p-2.5 bg-slate-950 rounded border border-slate-800 text-xs font-mono hover:border-indigo-500 transition"
                >
                  <div className="font-semibold text-white truncate">{file.label}</div>
                  <div className="text-[10px] text-slate-500 mt-0.5">AST Inspected</div>
                </div>
              ))}
            </div>
          </div>

          {/* Column 3: Classified Endpoints */}
          <div className="space-y-3">
            <div className="text-xs font-bold uppercase text-amber-400 flex items-center space-x-1.5 pb-2 border-b border-slate-800">
              <Globe className="w-4 h-4" />
              <span>Classified Endpoints ({endpoints.length})</span>
            </div>
            <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
              {endpoints.map((ep) => {
                let badgeColor = 'bg-slate-800 text-slate-300'
                if (ep.category === 'auth') badgeColor = 'bg-purple-950 text-purple-300 border border-purple-800'
                if (ep.category === 'payment') badgeColor = 'bg-emerald-950 text-emerald-300 border border-emerald-800'
                if (ep.category === 'admin') badgeColor = 'bg-rose-950 text-rose-300 border border-rose-800'

                return (
                  <div
                    key={ep.id}
                    className="p-2.5 bg-slate-950 rounded border border-slate-800 text-xs font-mono hover:border-amber-500 transition"
                  >
                    <div className="font-semibold text-white truncate">{ep.label}</div>
                    <div className="flex flex-wrap items-center gap-1.5 mt-1">
                      <span className={`text-[9px] uppercase px-1.5 py-0.5 rounded font-bold ${badgeColor}`}>
                        {ep.category || 'public'}
                      </span>
                      {ep.guards && ep.guards.length > 0 && (
                        <span className="text-[9px] px-1.5 py-0.5 rounded font-semibold bg-emerald-950/80 text-emerald-300 border border-emerald-800">
                          Guarded: {ep.guards.join(', ')}
                        </span>
                      )}
                      {ep.ui_only_flags && ep.ui_only_flags.length > 0 && (
                        <span className="text-[9px] px-1.5 py-0.5 rounded font-semibold bg-slate-800 text-slate-400">
                          UI-only: {ep.ui_only_flags.join(', ')}
                        </span>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

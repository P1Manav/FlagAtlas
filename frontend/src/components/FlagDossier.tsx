import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { FlagDossier as FlagDossierType } from '../types'
import {
  X,
  Shield,
  FileCode,
  GitBranch,
  AlertOctagon,
  Radar,
  Scale,
  History,
  CheckCircle,
} from 'lucide-react'

interface FlagDossierProps {
  flagName: string | null
  onClose: () => void
  onActionClick?: (flagName: string, env: string, currentEnabled: boolean) => void
}

export const FlagDossier: React.FC<FlagDossierProps> = ({
  flagName,
  onClose,
  onActionClick,
}) => {
  const [dossier, setDossier] = useState<FlagDossierType | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    if (flagName) {
      window.addEventListener('keydown', handleKeyDown)
      return () => window.removeEventListener('keydown', handleKeyDown)
    }
  }, [flagName, onClose])

  useEffect(() => {
    if (!flagName) return
    setLoading(true)
    setError(null)
    api
      .getFlagDossier(flagName)
      .then((data) => setDossier(data))
      .catch((err) => setError(err.message || 'Failed to load flag dossier'))
      .finally(() => setLoading(false))
  }, [flagName])

  if (!flagName) return null

  return (
    <div className="fixed inset-0 z-50 overflow-hidden bg-black/60 backdrop-blur-sm flex justify-end">
      <div className="w-full max-w-2xl bg-slate-900 border-l border-slate-800 text-slate-100 p-6 flex flex-col h-full shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-800">
          <div className="flex items-center space-x-2">
            <Shield className="w-6 h-6 text-cyan-400" />
            <div>
              <h2 className="text-xl font-bold font-mono tracking-tight text-white">{flagName}</h2>
              <span className="text-xs text-slate-400">Security & Operational Dossier</span>
            </div>
          </div>
          <button
            id="btn-close-flag-dossier"
            aria-label="Close Flag Dossier"
            onClick={onClose}
            className="p-1 rounded-md text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Loading / Error states */}
        {loading && (
          <div className="flex-1 flex items-center justify-center text-sm text-slate-400">
            Analyzing codebase AST, policies, and ledger history...
          </div>
        )}

        {error && (
          <div className="p-4 my-4 bg-rose-950/80 border border-rose-800 rounded-lg text-rose-200 text-xs">
            {error}
          </div>
        )}

        {/* Content Body */}
        {dossier && (
          <div className="flex-1 overflow-y-auto space-y-6 py-4 pr-2">
            {/* Environment States & Action triggers */}
            <div className="bg-slate-950 p-4 rounded-lg border border-slate-800">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">
                  Live Environment States
                </span>
                <span
                  className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase ${
                    dossier.importance === 'critical'
                      ? 'bg-rose-950 text-rose-300 border border-rose-800'
                      : dossier.importance === 'high'
                      ? 'bg-amber-950 text-amber-300 border border-amber-800'
                      : 'bg-slate-800 text-slate-300'
                  }`}
                >
                  {dossier.importance} Importance
                </span>
              </div>
              <div className="grid grid-cols-3 gap-3">
                {Object.entries(dossier.states || {}).map(([env, state]) => (
                  <div
                    key={env}
                    className="p-3 bg-slate-900 rounded border border-slate-800 flex flex-col justify-between"
                  >
                    <div>
                      <div className="text-[11px] font-semibold text-slate-400 uppercase">{env}</div>
                      <div
                        className={`text-xs font-bold mt-1 ${
                          state.enabled ? 'text-emerald-400' : 'text-slate-500'
                        }`}
                      >
                        {state.enabled ? '● ENABLED' : '○ DISABLED'}
                      </div>
                    </div>
                    {onActionClick && (
                      <button
                        onClick={() => onActionClick(flagName, env, state.enabled)}
                        className="mt-2 text-[10px] py-1 px-2 bg-slate-800 hover:bg-slate-700 text-cyan-300 rounded text-center transition"
                      >
                        Stage Change
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {/* Confidence & Importance Bar */}
            <div className="flex items-center justify-between text-xs px-1 text-slate-400">
              <span className="font-mono">
                Evidence Confidence:{' '}
                <strong className="text-cyan-400">{Math.round((dossier.confidence ?? 0.5) * 100)}%</strong>
              </span>
              <span className="text-[11px] text-slate-500 font-mono">
                Formula: share of AST refs, endpoints, topology & metadata
              </span>
            </div>

            {/* What it protects */}
            <div className="p-3 bg-slate-950 rounded-lg border border-slate-800 text-xs">
              <div className="flex items-center space-x-1.5 font-bold text-slate-300 mb-1">
                <Shield className="w-3.5 h-3.5 text-cyan-400" />
                <span>What It Protects</span>
              </div>
              <p className="text-slate-400 leading-relaxed">{dossier.what_it_protects}</p>
            </div>

            {/* Effect When Off vs Effect When Missing or Deleted */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="p-3 bg-slate-950 rounded-lg border border-slate-800 text-xs">
                <div className="flex items-center space-x-1.5 font-bold text-amber-300 mb-1">
                  <AlertOctagon className="w-3.5 h-3.5 text-amber-400" />
                  <span>Effect When Off</span>
                </div>
                <p className="text-slate-400 leading-relaxed">{dossier.effect_when_off || dossier.effect_of_absence}</p>
              </div>

              <div className="p-3 bg-slate-950 rounded-lg border border-slate-800 text-xs">
                <div className="flex items-center space-x-1.5 font-bold text-rose-300 mb-1">
                  <AlertOctagon className="w-3.5 h-3.5 text-rose-400" />
                  <span>Effect When Missing or Deleted</span>
                </div>
                <p className="text-slate-400 leading-relaxed">{dossier.effect_when_missing_or_deleted || 'default not statically visible'}</p>
              </div>
            </div>

            {/* Active Controls & Protections */}
            <div className="bg-slate-950 p-4 rounded-lg border border-slate-800">
              <div className="flex items-center space-x-1.5 text-xs font-bold text-slate-300 mb-3">
                <Shield className="w-4 h-4 text-emerald-400" />
                <span>Active FlagAtlas Controls</span>
                <span className="text-[10px] text-slate-500 ml-auto">
                  {dossier.protections?.length || 0} active
                </span>
              </div>
              <div className="space-y-1.5">
                {dossier.protections?.length ? (
                  dossier.protections.map((p, idx) => (
                    <div key={idx} className="flex items-center space-x-2 text-xs text-slate-300 bg-slate-900/60 px-2.5 py-1.5 rounded border border-slate-800 font-mono">
                      <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
                      <span>{p}</span>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-slate-500 italic">No FlagAtlas controls currently cover this flag</p>
                )}
              </div>
            </div>

            {/* AI Explanation if present */}
            {dossier.ai_explanation && (
              <div className="p-3 bg-indigo-950/30 rounded-lg border border-indigo-800/50 text-xs">
                <div className="flex items-center space-x-1.5 font-bold text-indigo-300 mb-1">
                  <span>AI Explanation (Local Model / Informational Only)</span>
                </div>
                <p className="text-slate-300 leading-relaxed">{dossier.ai_explanation}</p>
              </div>
            )}

            {/* AST Code References (file:line) */}
            <div className="bg-slate-950 p-4 rounded-lg border border-slate-800">
              <div className="flex items-center space-x-1.5 text-xs font-bold text-slate-300 mb-3">
                <FileCode className="w-4 h-4 text-cyan-400" />
                <span>Verified AST Code References</span>
                <span className="text-[10px] text-slate-500 ml-auto">
                  {dossier.code_references?.length || 0} occurrences
                </span>
              </div>
              <div className="space-y-2">
                {dossier.code_references?.length ? (
                  dossier.code_references.map((ref, idx) => (
                    <div
                      key={idx}
                      className="p-2.5 bg-slate-900 rounded border border-slate-800 font-mono text-xs"
                    >
                      <div className="text-cyan-300 font-semibold mb-1">
                        {ref.file}:{ref.line}
                      </div>
                      {ref.code_snippet && (
                        <pre className="text-[11px] text-slate-400 bg-slate-950 p-2 rounded overflow-x-auto">
                          {ref.code_snippet}
                        </pre>
                      )}
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-slate-500 italic">No direct code references found in AST scan.</p>
                )}
              </div>
            </div>

            {/* Dependencies */}
            <div className="bg-slate-950 p-4 rounded-lg border border-slate-800">
              <div className="flex items-center space-x-1.5 text-xs font-bold text-slate-300 mb-3">
                <GitBranch className="w-4 h-4 text-indigo-400" />
                <span>Flag Dependencies & Topology</span>
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div>
                  <span className="text-slate-500 block mb-1">Depends On:</span>
                  {dossier.dependencies?.depends_on?.length ? (
                    <div className="flex flex-wrap gap-1">
                      {dossier.dependencies.depends_on.map((dep) => (
                        <span key={dep} className="px-2 py-0.5 bg-slate-900 rounded border border-slate-800 font-mono text-cyan-300">
                          {dep}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <span className="text-slate-600 italic">None</span>
                  )}
                </div>
                <div>
                  <span className="text-slate-500 block mb-1">Depended On By:</span>
                  {dossier.dependencies?.depended_on_by?.length ? (
                    <div className="flex flex-wrap gap-1">
                      {dossier.dependencies.depended_on_by.map((dep) => (
                        <span key={dep} className="px-2 py-0.5 bg-slate-900 rounded border border-slate-800 font-mono text-indigo-300">
                          {dep}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <span className="text-slate-600 italic">None</span>
                  )}
                </div>
              </div>
            </div>

            {/* Leak Findings & Policy Violations */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="p-3 bg-slate-950 rounded-lg border border-slate-800 text-xs">
                <div className="flex items-center space-x-1.5 font-bold text-slate-300 mb-2">
                  <Radar className="w-3.5 h-3.5 text-amber-400" />
                  <span>Leak Radar Exposure</span>
                </div>
                {dossier.leak_findings?.exposed_in_client_key ? (
                  <div className="p-2 bg-amber-950/40 border border-amber-800 rounded text-amber-200">
                    <p className="font-semibold">Exposed in Client-side Key!</p>
                    <p className="text-[11px] opacity-80 mt-0.5">
                      Flag state or value is returned via public client environment SDK.
                    </p>
                  </div>
                ) : (
                  <div className="p-2 bg-emerald-950/30 border border-emerald-900 rounded text-emerald-300">
                    <CheckCircle className="w-3.5 h-3.5 inline mr-1" />
                    <span>Server-key isolated only.</span>
                  </div>
                )}
              </div>

              <div className="p-3 bg-slate-950 rounded-lg border border-slate-800 text-xs">
                <div className="flex items-center space-x-1.5 font-bold text-slate-300 mb-2">
                  <Scale className="w-3.5 h-3.5 text-purple-400" />
                  <span>Policy Violations</span>
                </div>
                {dossier.policy_violations?.length ? (
                  <div className="space-y-1">
                    {dossier.policy_violations.map((v, i) => (
                      <div key={i} className="p-1.5 bg-rose-950/50 border border-rose-900 rounded text-rose-200 text-[11px]">
                        <span className="font-semibold uppercase text-rose-400">[{v.severity}]</span> {v.message}
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="p-2 bg-emerald-950/30 border border-emerald-900 rounded text-emerald-300">
                    <CheckCircle className="w-3.5 h-3.5 inline mr-1" />
                    <span>All policies satisfied.</span>
                  </div>
                )}
              </div>
            </div>

            {/* Ledger Change History */}
            <div className="bg-slate-950 p-4 rounded-lg border border-slate-800">
              <div className="flex items-center space-x-1.5 text-xs font-bold text-slate-300 mb-3">
                <History className="w-4 h-4 text-cyan-400" />
                <span>Immutable Ledger History</span>
              </div>
              <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                {dossier.history?.length ? (
                  dossier.history.map((entry) => (
                    <div
                      key={entry.seq}
                      className="p-2 bg-slate-900 rounded border border-slate-800 text-xs flex items-center justify-between font-mono"
                    >
                      <div className="space-x-2">
                        <span className="text-cyan-400 font-bold">#{entry.seq}</span>
                        <span className="text-slate-400">[{entry.environment}]</span>
                        <span className="text-slate-200">{entry.event_type}</span>
                        <span className="text-slate-500 text-[10px]">by {entry.actor}</span>
                      </div>
                      <span className="text-[10px] text-slate-500">
                        {new Date(entry.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-slate-500 italic">No changes recorded in ledger yet.</p>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

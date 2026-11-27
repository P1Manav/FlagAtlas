import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { PolicyViolation } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import {
  FileCheck2,
  AlertTriangle,
  RotateCcw,
  ShieldCheck,
  ShieldAlert,
  ArrowRight,
  Info,
  CheckCircle2,
  RefreshCw,
  Zap,
} from 'lucide-react'

interface PolicyBoardProps {
  onRemediate: (flagName: string, env: string, targetEnabled: boolean, reason: string) => void
}

export const PolicyBoard: React.FC<PolicyBoardProps> = ({ onRemediate }) => {
  const [violations, setViolations] = useState<PolicyViolation[]>([])
  const [activeRules, setActiveRules] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  const loadPolicies = async () => {
    setLoading(true)
    try {
      const res = await api.getPolicyViolations()
      setViolations(res.violations || [])
      setActiveRules(res.active_rules || [])
    } catch (err: any) {
      console.error('Failed to load policies:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadPolicies()
  }, [])

  const getSeverityBadge = (sev: string) => {
    switch (sev) {
      case 'CRITICAL':
        return 'bg-rose-950 text-rose-300 border-rose-800'
      case 'HIGH':
        return 'bg-orange-950 text-orange-300 border-orange-800'
      default:
        return 'bg-amber-950 text-amber-300 border-amber-800'
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <FileCheck2 className="w-6 h-6 text-purple-400" />
            <span>Policy Violation Board</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Declarative YAML governance rules evaluated across environments. Automated reverts are cryptographically ledger-recorded.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="policies" />
          <button
            onClick={loadPolicies}
            className="self-start md:self-auto px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Re-evaluate Policies</span>
          </button>
        </div>
      </div>

      {/* Active Violations List */}
      <div className="space-y-4">
        <h2 className="text-sm font-semibold text-slate-300 uppercase tracking-wider flex items-center space-x-2">
          <span>Live Policy Violations</span>
          <span className="px-2 py-0.5 rounded-full bg-slate-800 text-xs font-bold text-slate-400">
            {violations.length}
          </span>
        </h2>

        {violations.length === 0 ? (
          <div className="p-8 bg-slate-900 rounded-xl border border-slate-800 text-center text-slate-400">
            <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
            <p className="font-semibold text-white">No violations yet — All Governance Policies Satisfied</p>
            <p className="text-xs text-slate-400 mt-1">
              Open <a href="http://127.0.0.1:8200/lab" target="_blank" rel="noopener noreferrer" className="text-cyan-400 underline">Scenario Lab</a> and run Scenario 1, 2, 3, or 4 to trigger policy violations.
            </p>
          </div>
        ) : (
          violations.map((violation) => (
            <div
              key={violation.id || violation.rule_id + violation.flag_name}
              className="bg-slate-900 rounded-xl border border-slate-800 p-5 shadow-lg space-y-3"
            >
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                <div className="flex items-center space-x-2">
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase border ${getSeverityBadge(
                      violation.severity
                    )}`}
                  >
                    {violation.severity}
                  </span>
                  <span className="font-mono font-bold text-white text-base">
                    {violation.flag_name}
                  </span>
                  <span className="text-xs text-slate-400 uppercase">
                    [{violation.environment}]
                  </span>
                </div>

                {/* Automation Badges */}
                <div className="flex items-center space-x-2 text-xs">
                  {violation.auto_reverted ? (
                    <span className="px-2 py-0.5 rounded bg-emerald-950 text-emerald-300 border border-emerald-800 font-semibold flex items-center space-x-1">
                      <Zap className="w-3 h-3 text-emerald-400" />
                      <span>Auto-Reverted via Action Service</span>
                    </span>
                  ) : violation.loop_guarded ? (
                    <span className="px-2 py-0.5 rounded bg-amber-950 text-amber-300 border border-amber-800 font-semibold flex items-center space-x-1">
                      <RotateCcw className="w-3 h-3 text-amber-400" />
                      <span>Loop-Guarded Cooldown</span>
                    </span>
                  ) : null}

                  <span className="font-mono text-[11px] text-purple-300 bg-purple-950/60 px-2 py-0.5 rounded border border-purple-800">
                    {violation.rule_id}
                  </span>
                </div>
              </div>

              {/* Message */}
              <p className="text-xs text-slate-300 leading-relaxed">{violation.message}</p>

              {/* Action Button */}
              <div className="pt-2 flex items-center justify-between border-t border-slate-800/80">
                <span className="text-[11px] text-slate-500">
                  First detected:{' '}
                  {(() => {
                    const rawTs = violation.first_seen || violation.last_seen || (violation as any).detected_at
                    if (!rawTs) return 'Just now'
                    const parsed = new Date(rawTs)
                    return Number.isNaN(parsed.getTime()) ? String(rawTs) : parsed.toLocaleString()
                  })()}
                </span>

                <button
                  onClick={() => {
                    const rem = (violation as any).remediation || {}
                    const targetEnabled =
                      typeof rem.target_enabled === 'boolean'
                        ? rem.target_enabled
                        : violation.rule_id === 'payment_flags_require_approval' ||
                            violation.flag_name.includes('auth') ||
                            violation.flag_name.includes('guard')
                          ? true
                          : false
                    onRemediate(
                      violation.flag_name,
                      violation.environment,
                      targetEnabled,
                      `Policy remediation for rule ${violation.rule_id}`
                    )
                  }}
                  className="px-3 py-1.5 bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white font-semibold text-xs rounded transition flex items-center space-x-1.5 shadow"
                >
                  <span>Fix with Action Service</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          ))
        )}
      </div>

      {/* Active Rules Catalog */}
      <div className="bg-slate-900 rounded-xl border border-slate-800 p-5 space-y-4">
        <h2 className="text-sm font-semibold text-slate-300 uppercase tracking-wider flex items-center space-x-1.5">
          <ShieldCheck className="w-4 h-4 text-cyan-400" />
          <span>Active Declarative Policy Rules (YAML Policy Engine)</span>
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {activeRules.map((rule, idx) => (
            <div
              key={idx}
              className="p-3 bg-slate-950 rounded-lg border border-slate-800 text-xs space-y-1.5"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono font-bold text-cyan-400">{rule.id}</span>
                <span className="text-[10px] uppercase font-bold text-slate-500">
                  {rule.type || 'state_constraint'}
                </span>
              </div>
              <p className="text-slate-400">{rule.description || rule.message}</p>
              {rule.auto_revert && (
                <div className="text-[10px] text-emerald-400 font-semibold">
                  ✓ Action Service Auto-Revert Enabled
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

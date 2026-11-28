import React, { useEffect, useState, useMemo } from 'react'
import { api } from '../api/client'
import type { PolicyViolation } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { GlassPanel, Stat, MonoLabel, RiskBadge, EmptyState } from '../ui'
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
  Sliders,
  Clock,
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

  // Partition violations into Kanban Columns
  const kanban = useMemo(() => {
    const open: PolicyViolation[] = []
    const autoReverted: PolicyViolation[] = []
    const loopGuarded: PolicyViolation[] = []
    const resolved: PolicyViolation[] = []

    violations.forEach((v) => {
      if (v.loop_guarded || (v as any).status === 'loop_guarded') {
        loopGuarded.push(v)
      } else if (v.auto_reverted || (v as any).status === 'auto_reverted') {
        autoReverted.push(v)
      } else if (v.status === 'RESOLVED' || (v as any).status === 'resolved') {
        resolved.push(v)
      } else {
        open.push(v)
      }
    })

    return { open, autoReverted, loopGuarded, resolved }
  }, [violations])

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="GOVERNANCE & REMEDIATION" coordinate="POL-006 / DETECT-REVERT" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#EAF0FF] flex items-center space-x-2.5 mt-1">
            <FileCheck2 className="w-7 h-7 text-sky-400" />
            <span>Policy Violation Board</span>
          </h1>
          <p className="text-xs font-mono text-[#8FA0C4] mt-1">
            Declarative YAML governance rules evaluated across environments. Direct Flagsmith changes are detected and reverted afterwards via Action Service.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="policies" />
          <button
            onClick={loadPolicies}
            className="px-3.5 py-1.5 bg-[#0B1020] hover:bg-[#111833] text-slate-200 text-xs font-mono rounded-xl border border-white/10 flex items-center space-x-1.5 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Re-evaluate</span>
          </button>
        </div>
      </div>

      {/* Honest Disclosure Callout Banner */}
      <GlassPanel className="p-4 border-cyan-500/20 bg-cyan-500/5 flex items-start gap-3">
        <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
        <p className="text-xs font-mono text-slate-300 leading-relaxed">
          <strong>Enforcement Disclosure:</strong> Open-source Flagsmith does not intercept raw database writes.
          FlagAtlas operates as a continuous auditor: unauthorized or invalid flag changes in Flagsmith are detected within seconds and reverted afterwards via Action Service, writing an immutable SHA-256 ledger record.
        </p>
      </GlassPanel>

      {/* Kanban Column View */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 items-start">
        {/* 1. Open Violations */}
        <div className="space-y-3">
          <div className="flex items-center justify-between p-2.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-xs font-mono">
            <span className="font-bold text-rose-300 flex items-center gap-1.5">
              <ShieldAlert className="w-4 h-4 text-rose-400" />
              <span>Open Breaches</span>
            </span>
            <span className="px-2 py-0.5 rounded-full bg-rose-500/20 text-rose-300 font-bold">
              {kanban.open.length}
            </span>
          </div>

          {kanban.open.length === 0 ? (
            <div className="p-6 rounded-2xl bg-[#06080F]/40 border border-white/5 text-center text-xs font-mono text-slate-500">
              No open breaches.
            </div>
          ) : (
            kanban.open.map((v) => (
              <GlassPanel key={v.id || v.rule_id} className="p-4 border-rose-500/30 space-y-3" hoverEffect>
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono font-bold text-white">{v.flag_name}</span>
                  <RiskBadge level={v.severity || 'high'} />
                </div>
                <div className="text-xs text-slate-300 font-sans">{v.message}</div>
                <div className="text-[10px] font-mono text-slate-400">
                  rule: <code className="text-cyan-300">{v.rule_id}</code> • env: {v.environment}
                </div>
                <button
                  type="button"
                  onClick={() => onRemediate(v.flag_name, v.environment, false, `Remediate ${v.rule_id}`)}
                  className="w-full py-1.5 rounded-lg bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-white text-xs font-mono font-medium transition shadow"
                >
                  Fix with Action Service →
                </button>
              </GlassPanel>
            ))
          )}
        </div>

        {/* 2. Auto-Reverted */}
        <div className="space-y-3">
          <div className="flex items-center justify-between p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/20 text-xs font-mono">
            <span className="font-bold text-amber-300 flex items-center gap-1.5">
              <Zap className="w-4 h-4 text-[#E8B04B]" />
              <span>Auto-Reverted</span>
            </span>
            <span className="px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 font-bold">
              {kanban.autoReverted.length}
            </span>
          </div>

          {kanban.autoReverted.length === 0 ? (
            <div className="p-6 rounded-2xl bg-[#06080F]/40 border border-white/5 text-center text-xs font-mono text-slate-500">
              No auto-reverted flags.
            </div>
          ) : (
            kanban.autoReverted.map((v) => (
              <GlassPanel key={v.id || v.rule_id} className="p-4 border-amber-500/30 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono font-bold text-[#E8B04B]">{v.flag_name}</span>
                  <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-amber-500/20 text-amber-300">
                    REVERTED
                  </span>
                </div>
                <div className="text-xs text-slate-300 font-sans">{v.message}</div>
                <div className="text-[10px] font-mono text-slate-400">
                  Action Service restored state in {v.environment}.
                </div>
              </GlassPanel>
            ))
          )}
        </div>

        {/* 3. Loop-Guarded */}
        <div className="space-y-3">
          <div className="flex items-center justify-between p-2.5 rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-xs font-mono">
            <span className="font-bold text-indigo-300 flex items-center gap-1.5">
              <RotateCcw className="w-4 h-4 text-indigo-400" />
              <span>Loop-Guarded</span>
            </span>
            <span className="px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 font-bold">
              {kanban.loopGuarded.length}
            </span>
          </div>

          {kanban.loopGuarded.length === 0 ? (
            <div className="p-6 rounded-2xl bg-[#06080F]/40 border border-white/5 text-center text-xs font-mono text-slate-500">
              Flapping loop guard idle.
            </div>
          ) : (
            kanban.loopGuarded.map((v) => (
              <GlassPanel key={v.id || v.rule_id} className="p-4 border-indigo-500/30 space-y-2">
                <span className="text-xs font-mono font-bold text-indigo-300">{v.flag_name}</span>
                <p className="text-xs text-slate-400">Auto-revert suspended to prevent infinite flapping cycles.</p>
              </GlassPanel>
            ))
          )}
        </div>

        {/* 4. Active Rules (Governance Contract) */}
        <div className="space-y-3">
          <div className="flex items-center justify-between p-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-xs font-mono">
            <span className="font-bold text-emerald-300 flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              <span>Active YAML Rules</span>
            </span>
            <span className="px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 font-bold">
              {activeRules.length}
            </span>
          </div>

          {activeRules.map((r) => (
            <GlassPanel key={r.id} className="p-3.5 border-white/8 space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono font-semibold text-[#EAF0FF]">{r.name || r.id}</span>
                <span className="text-[10px] font-mono text-emerald-400">ACTIVE</span>
              </div>
              <p className="text-[11px] text-slate-400 line-clamp-2">{r.description}</p>
            </GlassPanel>
          ))}
        </div>
      </div>
    </div>
  )
}

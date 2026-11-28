import React, { useEffect, useState, useCallback } from 'react'
import { api } from '../api/client'
import type { ExperimentGuardResponse, ExperimentItem, ExperimentFinding } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { GlassPanel, MonoLabel } from '../ui'
import {
  FlaskConical,
  AlertTriangle,
  ShieldAlert,
  CheckCircle2,
  RefreshCw,
  Layers,
  ArrowRight,
  Shield,
  HelpCircle,
  ExternalLink,
} from 'lucide-react'

export const ExperimentGuard: React.FC = () => {
  const [data, setData] = useState<ExperimentGuardResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [selectedEnv, setSelectedEnv] = useState<string>('all')
  const [actionSuccess, setActionSuccess] = useState<string | null>(null)
  const [actionLoading, setActionLoading] = useState<string | null>(null)

  const loadExperiments = useCallback(async () => {
    setLoading(true)
    try {
      const envParam = selectedEnv === 'all' ? undefined : selectedEnv
      const res = await api.getExperiments(envParam)
      setData(res)
    } catch (err: any) {
      console.error('Failed to load experiments:', err)
    } finally {
      setLoading(false)
    }
  }, [selectedEnv])

  useEffect(() => {
    loadExperiments()
  }, [loadExperiments])

  const handleRemediate = async (finding: ExperimentFinding) => {
    setActionLoading(finding.flag_name)
    setActionSuccess(null)
    try {
      const res = await api.previewAction({
        flag_name: finding.flag_name,
        environment: finding.environment.toLowerCase(),
        target_state: { enabled: false },
        reason: `Experiment Guard Remediation: ${finding.rule_id} (${finding.title})`,
      })
      setActionSuccess(`Remediation action created: ${res.diff_hash.slice(0, 8)} (${res.diff_summary || 'Proposed disable'})`)
      await loadExperiments()
    } catch (err: any) {
      alert(`Remediation failed: ${err.message || err}`)
    } finally {
      setActionLoading(null)
    }
  }

  const getSeverityBadge = (sev: string) => {
    switch (sev) {
      case 'CRITICAL':
        return 'bg-rose-500/20 text-rose-300 border-rose-500/40'
      case 'HIGH':
        return 'bg-orange-500/20 text-orange-300 border-orange-500/40'
      case 'MEDIUM':
        return 'bg-amber-500/20 text-amber-300 border-amber-500/40'
      default:
        return 'bg-white/5 text-slate-300 border-white/10'
    }
  }

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'healthy':
        return 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
      case 'misconfigured':
        return 'bg-rose-500/20 text-rose-300 border-rose-500/40'
      case 'at_risk':
        return 'bg-amber-500/20 text-amber-300 border-amber-500/40'
      default:
        return 'bg-white/5 text-slate-300 border-white/10'
    }
  }

  const variantColors = ['#06b6d4', '#10b981', '#f59e0b', '#ec4899', '#8b5cf6']

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="MULTIVARIATE ALLOCATIONS" coordinate="EXP-008 / SPLIT-GUARD" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#EAF0FF] flex items-center space-x-2.5 mt-1">
            <FlaskConical className="w-7 h-7 text-cyan-400" />
            <span>Experiment Guard (Multivariate Safety & Split Audit)</span>
          </h1>
          <p className="text-sm text-slate-400 font-sans mt-1">
            Deterministic security & allocation auditing for Flagsmith multivariate flags, variant leakage, and audience privacy.
          </p>
        </div>

        <div className="flex items-center space-x-3">
          <select
            value={selectedEnv}
            onChange={(e) => setSelectedEnv(e.target.value)}
            className="bg-[#1F044D] border border-white/10 rounded-xl px-3 py-1.5 text-xs text-slate-200 font-mono font-medium focus:outline-none focus:border-cyan-500"
          >
            <option value="all">All Environments</option>
            <option value="production">Production</option>
            <option value="staging">Staging</option>
            <option value="development">Development</option>
          </select>

          <PageHelpButton tabId="experiments" />

          <button
            onClick={loadExperiments}
            className="px-3.5 py-1.5 bg-[#1F044D] hover:bg-[#2E0973] text-[#EAF0FF] text-xs font-mono font-semibold rounded-xl border border-white/10 flex items-center space-x-2 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Refresh Experiments</span>
          </button>
        </div>
      </div>

      {actionSuccess && (
        <GlassPanel className="p-3 border-emerald-500/40 bg-emerald-950/30 text-emerald-300 text-xs flex items-center justify-between font-mono">
          <span>{actionSuccess}</span>
          <button onClick={() => setActionSuccess(null)} className="text-emerald-400 hover:text-emerald-200 font-bold ml-2">
            &times;
          </button>
        </GlassPanel>
      )}

      {/* Summary KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <GlassPanel className="p-4">
          <div className="text-xs text-slate-400 font-mono font-semibold uppercase">Total Experiments</div>
          <div className="text-2xl font-serif font-bold text-white mt-1">{data?.summary.total_experiments ?? 0}</div>
          <div className="text-[11px] text-slate-500 font-mono mt-1">Audited multivariate flags</div>
        </GlassPanel>

        <GlassPanel className="p-4 border-rose-500/20">
          <div className="text-xs text-rose-400 font-mono font-semibold uppercase">Misconfigured Weights</div>
          <div className="text-2xl font-serif font-bold text-rose-300 mt-1">{data?.summary.misconfigured_weights_count ?? 0}</div>
          <div className="text-[11px] text-slate-500 font-mono mt-1">Allocation sum != 100%</div>
        </GlassPanel>

        <GlassPanel className="p-4 border-amber-500/20">
          <div className="text-xs text-amber-400 font-mono font-semibold uppercase">At-Risk Experiments</div>
          <div className="text-2xl font-serif font-bold text-amber-300 mt-1">{data?.summary.at_risk_count ?? 0}</div>
          <div className="text-[11px] text-slate-500 font-mono mt-1">High/Critical security findings</div>
        </GlassPanel>

        <GlassPanel className="p-4 border-cyan-500/20">
          <div className="text-xs text-cyan-400 font-mono font-semibold uppercase">Active Violations</div>
          <div className="text-2xl font-serif font-bold text-cyan-300 mt-1">{data?.summary.total_findings ?? 0}</div>
          <div className="text-[11px] text-slate-500 font-mono mt-1">5 deterministic rules evaluated</div>
        </GlassPanel>
      </div>

      {/* Visual Variant Splits DAG / Stacked Bars */}
      <GlassPanel className="p-5 space-y-4">
        <h2 className="text-xs font-mono font-bold text-slate-200 uppercase tracking-wider flex items-center space-x-1.5">
          <Layers className="w-4 h-4 text-cyan-400" />
          <span>Multivariate Percentage Split Allocations</span>
        </h2>

        {data?.experiments && data.experiments.length > 0 ? (
          <div className="space-y-4">
            {data.experiments.map((exp) => (
              <div
                key={`${exp.flag_name}-${exp.environment}`}
                className="bg-[#130031] p-4 rounded-xl border border-white/8 space-y-3"
              >
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                  <div>
                    <div className="flex items-center space-x-2">
                      <span className="font-mono font-bold text-white text-sm">{exp.flag_name}</span>
                      <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold uppercase border ${getStatusBadge(exp.status)}`}>
                        {exp.status}
                      </span>
                      <span className="text-[10px] bg-white/5 text-slate-300 px-1.5 py-0.5 rounded uppercase font-mono">
                        {exp.environment}
                      </span>
                    </div>
                    <div className="text-xs text-slate-400 font-mono mt-0.5">
                      Total Allocation: <strong className={exp.total_weight !== 100 ? 'text-rose-400' : 'text-emerald-400'}>{exp.total_weight}%</strong>
                      {exp.total_weight !== 100 && ' (Misconfigured Allocation)'}
                    </div>
                  </div>

                  <div className="flex items-center space-x-1">
                    {exp.tags.map((t) => (
                      <span key={t} className="text-[9px] px-1.5 py-0.5 bg-white/5 text-slate-400 rounded border border-white/10 font-mono">
                        {t}
                      </span>
                    ))}
                  </div>
                </div>

                {/* Horizontal Stacked Bar */}
                <div className="h-6 w-full bg-[#1F044D] rounded-lg overflow-hidden flex border border-white/10">
                  {/* Control variant */}
                  {exp.control_percentage > 0 && (
                    <div
                      style={{ width: `${Math.min(100, exp.control_percentage)}%`, backgroundColor: '#334155' }}
                      className="h-full flex items-center justify-center text-[10px] font-mono font-bold text-slate-200 truncate px-1 transition-all"
                      title={`Control: ${exp.control_percentage}% (${exp.control_value})`}
                    >
                      Ctrl {exp.control_percentage}%
                    </div>
                  )}

                  {/* Other variants */}
                  {exp.variants.map((v, idx) => (
                    <div
                      key={idx}
                      style={{
                        width: `${Math.min(100, v.percentage)}%`,
                        backgroundColor: variantColors[idx % variantColors.length],
                      }}
                      className="h-full flex items-center justify-center text-[10px] font-mono font-bold text-slate-950 truncate px-1 transition-all"
                      title={`Variant ${idx + 1}: ${v.percentage}% (${v.value})`}
                    >
                      V{idx + 1} {v.percentage}%
                    </div>
                  ))}
                </div>

                {/* Variant Breakdown Legend */}
                <div className="flex flex-wrap gap-3 text-xs font-mono pt-1">
                  <div className="flex items-center space-x-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-slate-600 inline-block" />
                    <span className="text-slate-400">Control ({exp.control_percentage}%):</span>
                    <span className="text-slate-200 truncate max-w-xs">{exp.control_value}</span>
                  </div>

                  {exp.variants.map((v, idx) => (
                    <div key={idx} className="flex items-center space-x-1.5">
                      <span
                        className="w-2.5 h-2.5 rounded-full inline-block"
                        style={{ backgroundColor: variantColors[idx % variantColors.length] }}
                      />
                      <span className="text-slate-400">Variant {idx + 1} ({v.percentage}%):</span>
                      <span className="text-slate-200 truncate max-w-xs">{v.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-8 text-center text-slate-500 text-xs font-mono">
            No active multivariate experiments discovered in this environment.
          </div>
        )}
      </GlassPanel>

      {/* Findings & Remediation Table */}
      <GlassPanel className="p-5 space-y-4">
        <h2 className="text-xs font-mono font-bold text-rose-400 uppercase tracking-wider flex items-center space-x-1.5">
          <ShieldAlert className="w-4 h-4" />
          <span>Security & Governance Findings ({data?.findings.length ?? 0})</span>
        </h2>

        {data?.findings && data.findings.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead className="bg-[#130031] text-slate-400 border-b border-white/10 uppercase text-[10px]">
                <tr>
                  <th className="p-3">Severity</th>
                  <th className="p-3">Rule</th>
                  <th className="p-3">Flag & Environment</th>
                  <th className="p-3">Evidence</th>
                  <th className="p-3">Recommendation</th>
                  <th className="p-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {data.findings.map((f, idx) => (
                  <tr key={idx} className="hover:bg-white/5 transition">
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase border ${getSeverityBadge(f.severity)}`}>
                        {f.severity}
                      </span>
                    </td>
                    <td className="p-3 font-semibold text-white">
                      <div>{f.title}</div>
                      <div className="text-[10px] text-slate-500 font-mono">{f.rule_id}</div>
                    </td>
                    <td className="p-3">
                      <div className="text-cyan-300 font-bold">{f.flag_name}</div>
                      <div className="text-[10px] text-slate-400 uppercase">{f.environment}</div>
                    </td>
                    <td className="p-3 text-slate-300 max-w-sm truncate" title={f.evidence}>
                      {f.evidence}
                    </td>
                    <td className="p-3 text-slate-400 max-w-sm truncate" title={f.recommendation}>
                      {f.recommendation}
                    </td>
                    <td className="p-3 text-right">
                      <button
                        onClick={() => handleRemediate(f)}
                        disabled={actionLoading === f.flag_name}
                        className="px-2.5 py-1 bg-gradient-to-r from-rose-600 to-amber-600 hover:from-rose-500 hover:to-amber-500 text-white rounded-lg font-mono font-semibold text-[11px] transition shadow flex items-center space-x-1 ml-auto"
                      >
                        {actionLoading === f.flag_name ? (
                          <RefreshCw className="w-3 h-3 animate-spin" />
                        ) : (
                          <Shield className="w-3 h-3" />
                        )}
                        <span>Remediate</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-6 bg-emerald-950/20 border border-emerald-900/40 rounded-xl text-emerald-300 text-xs flex items-center space-x-2 font-mono">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            <span>Zero multivariate governance or security findings detected across all experiments.</span>
          </div>
        )}
      </GlassPanel>
    </div>
  )
}

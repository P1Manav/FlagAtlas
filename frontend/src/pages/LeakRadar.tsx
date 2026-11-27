import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { LeakFinding } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import {
  Radio,
  AlertTriangle,
  KeyRound,
  ShieldAlert,
  CheckCircle2,
  Lock,
  EyeOff,
  Server,
  Globe,
  RefreshCw,
} from 'lucide-react'

export const LeakRadar: React.FC = () => {
  const [findings, setFindings] = useState<LeakFinding[]>([])
  const [summary, setSummary] = useState<Record<string, number>>({})
  const [loading, setLoading] = useState(true)

  const loadLeaks = async () => {
    setLoading(true)
    try {
      const res = await api.getLeaks()
      setFindings(res.findings || [])
      setSummary(res.summary || {})
    } catch (err: any) {
      console.error('Failed to load leaks:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadLeaks()
  }, [])

  const getSeverityStyle = (sev: string) => {
    switch (sev.toLowerCase()) {
      case 'critical':
        return 'bg-rose-950/60 border-rose-800 text-rose-300'
      case 'high':
        return 'bg-orange-950/60 border-orange-800 text-orange-300'
      default:
        return 'bg-amber-950/60 border-amber-800 text-amber-300'
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <Radio className="w-6 h-6 text-amber-400" />
            <span>Leak Radar & Exposure Map</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Detects secret flags leaked to client SDKs and public endpoints. All values strictly masked.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="leaks" />
          <button
            onClick={loadLeaks}
            className="self-start md:self-auto px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Rescan Exposures</span>
          </button>
        </div>
      </div>

      {/* Summary KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-slate-900 p-4 rounded-xl border border-slate-800">
          <div className="flex items-center space-x-2 text-rose-400 text-xs font-bold uppercase tracking-wider mb-1">
            <ShieldAlert className="w-4 h-4" />
            <span>Client Key Leaks</span>
          </div>
          <div className="text-3xl font-extrabold text-white">
            {summary.client_key_leaks || findings.filter((f) => f.key_type === 'client').length}
          </div>
          <p className="text-[11px] text-slate-500 mt-1">Secrets exposed in public mobile/web client key</p>
        </div>

        <div className="bg-slate-900 p-4 rounded-xl border border-slate-800">
          <div className="flex items-center space-x-2 text-amber-400 text-xs font-bold uppercase tracking-wider mb-1">
            <Globe className="w-4 h-4" />
            <span>Endpoint Exposures</span>
          </div>
          <div className="text-3xl font-extrabold text-white">
            {summary.endpoint_exposures || findings.filter((f) => f.endpoint).length}
          </div>
          <p className="text-[11px] text-slate-500 mt-1">Flags exposed on unauthenticated endpoints</p>
        </div>

        <div className="bg-slate-900 p-4 rounded-xl border border-slate-800">
          <div className="flex items-center space-x-2 text-cyan-400 text-xs font-bold uppercase tracking-wider mb-1">
            <EyeOff className="w-4 h-4" />
            <span>Synthetic Secret Masking</span>
          </div>
          <div className="text-3xl font-extrabold text-emerald-400">100%</div>
          <p className="text-[11px] text-slate-500 mt-1">Zero raw plaintext secrets in responses</p>
        </div>
      </div>

      {/* Leak Findings List */}
      <div className="space-y-4">
        <h2 className="text-sm font-semibold text-slate-300 uppercase tracking-wider">
          Detected Key & Flag Exposures
        </h2>

        {findings.length === 0 ? (
          <div className="p-8 bg-slate-900 rounded-xl border border-slate-800 text-center text-slate-400">
            <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
            <p className="font-semibold text-white">No Flag Leaks Detected</p>
            <p className="text-xs text-slate-400 mt-1">
              Open <a href="http://127.0.0.1:8200/lab" target="_blank" rel="noopener noreferrer" className="text-cyan-400 underline">Scenario Lab</a> and run Scenario 1 to inject a synthetic leaked secret.
            </p>
          </div>
        ) : (
          findings.map((leak, idx) => (
            <div
              key={idx}
              className="bg-slate-900 rounded-xl border border-slate-800 p-5 shadow-lg space-y-3"
            >
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                <div className="flex items-center space-x-2">
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase border ${getSeverityStyle(
                      leak.severity
                    )}`}
                  >
                    {leak.severity}
                  </span>
                  <span className="font-mono font-bold text-white text-base">{leak.flag_name}</span>
                  <span className="text-xs text-slate-400 uppercase">[{leak.environment}]</span>
                </div>

                <div className="flex items-center space-x-2 text-xs">
                  {leak.key_type === 'client' ? (
                    <span className="px-2 py-0.5 rounded bg-rose-950 text-rose-300 border border-rose-800 flex items-center space-x-1">
                      <Globe className="w-3 h-3" />
                      <span>Client Key Leak</span>
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700 flex items-center space-x-1">
                      <Server className="w-3 h-3" />
                      <span>Server Key Guard</span>
                    </span>
                  )}
                  {leak.endpoint && (
                    <span className="px-2 py-0.5 rounded bg-slate-950 text-cyan-400 border border-slate-800 font-mono">
                      {leak.endpoint}
                    </span>
                  )}
                </div>
              </div>

              {/* Description */}
              <p className="text-xs text-slate-300 leading-relaxed">{leak.description}</p>

              {/* Masked Secret Value Display */}
              <div className="bg-slate-950 p-2.5 rounded-lg border border-slate-800 flex items-center justify-between font-mono text-xs">
                <span className="text-slate-500 text-[11px]">Masked Leak Value:</span>
                <span className="text-amber-400 font-bold tracking-wider">{leak.masked_value}</span>
              </div>

              {/* Remediation Guide */}
              <div className="bg-slate-950/60 p-3 rounded-lg border border-slate-800 text-xs">
                <span className="text-cyan-400 font-semibold block mb-0.5">Remediation:</span>
                <span className="text-slate-400">{leak.remediation}</span>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}

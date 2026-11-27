import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import { PageHelpButton } from '../components/HelpAndGlossary'
import {
  Target,
  AlertTriangle,
  Users,
  ShieldAlert,
  CheckCircle2,
  RefreshCw,
  PieChart,
} from 'lucide-react'

export const Targeting: React.FC = () => {
  const [data, setData] = useState<{
    segments: any[]
    audience_breakdown: any[]
    sensitive_traits: any[]
  } | null>(null)
  const [loading, setLoading] = useState(true)

  const loadTargeting = async () => {
    setLoading(true)
    try {
      const res = await api.getTargeting()
      setData(res)
    } catch (err: any) {
      console.error('Failed to load targeting data:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadTargeting()
  }, [])

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <Target className="w-6 h-6 text-cyan-400" />
            <span>Targeting, Segments & Trait Privacy</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Evaluates audience distribution across sample synthetic identities and flags sensitive PII traits in targeting rules.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="targeting" />
          <button
            onClick={loadTargeting}
            className="self-start md:self-auto px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Re-evaluate Segments</span>
          </button>
        </div>
      </div>

      {/* Sensitive Trait Scanner Hero Alert */}
      <div className="space-y-3">
        <h2 className="text-sm font-semibold text-rose-400 uppercase tracking-wider flex items-center space-x-1.5">
          <ShieldAlert className="w-4 h-4" />
          <span>Sensitive PII Trait Radar Findings</span>
        </h2>

        {data?.sensitive_traits && data.sensitive_traits.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.sensitive_traits.map((trait, idx) => (
              <div
                key={idx}
                className="bg-slate-900 border-2 border-rose-900/80 rounded-xl p-4 shadow-xl space-y-2"
              >
                <div className="flex items-center justify-between">
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-rose-950 text-rose-300 border border-rose-800">
                    SENSITIVE TRAIT DETECTED
                  </span>
                  <span className="font-mono text-xs text-white font-bold">{trait.trait_key}</span>
                </div>
                <p className="text-xs text-slate-300">{trait.reason}</p>
                <div className="text-[11px] text-slate-500 font-mono">
                  Location: {trait.location || 'Flagsmith Segment Rule'}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-4 bg-emerald-950/30 border border-emerald-900 rounded-lg text-emerald-300 text-xs">
            <CheckCircle2 className="w-4 h-4 inline mr-1" />
            <span>
              Zero sensitive PII traits detected in targeting rules. Open{' '}
              <a href="http://127.0.0.1:8200/lab" target="_blank" rel="noopener noreferrer" className="underline text-cyan-300">
                Scenario Lab
              </a>{' '}
              and run Scenario 6 to add a sensitive demographic segment.
            </span>
          </div>
        )}
      </div>

      {/* Audience Breakdown Grid */}
      <div className="bg-slate-900 rounded-xl border border-slate-800 p-5 space-y-4">
        <h2 className="text-sm font-semibold text-slate-300 uppercase tracking-wider flex items-center space-x-1.5">
          <PieChart className="w-4 h-4 text-cyan-400" />
          <span>Audience Reach Breakdown (Evaluated from Synthetic Identities)</span>
        </h2>

        <div className="space-y-3">
          {!data?.audience_breakdown || data.audience_breakdown.length === 0 ? (
            <div className="p-3 bg-slate-950 rounded-lg border border-slate-800 text-xs text-slate-500 italic">
              No identities available from Flagsmith environment.
            </div>
          ) : (
            data.audience_breakdown.map((seg, idx) => {
              const pct = seg.percentage ?? (seg.count ? Math.round((seg.count / 20) * 100) : 0)
              return (
                <div key={idx} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-mono font-bold text-white">{seg.segment_name}</span>
                    <span className="text-slate-400">
                      <strong className="text-cyan-400">{seg.matched_identities ?? seg.count ?? 0}</strong> identities ({pct}%)
                    </span>
                  </div>
                  {/* Visual Progress Bar */}
                  <div className="w-full bg-slate-950 h-2.5 rounded-full overflow-hidden border border-slate-800">
                    <div
                      className="bg-gradient-to-r from-cyan-600 to-indigo-600 h-full rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(100, Math.max(5, pct))}%` }}
                    />
                  </div>
                </div>
              )
            })
          )}
        </div>
      </div>
    </div>
  )
}

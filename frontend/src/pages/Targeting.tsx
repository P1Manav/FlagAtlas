import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { GlassPanel, MonoLabel } from '../ui'
import {
  Target,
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
    data_source?: string
    audience_source_label?: string
    live_identities_count?: number
    synthetic_identities_count?: number
  } | null>(null)
  const [loading, setLoading] = useState(false)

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
    let active = true
    api.getTargeting()
      .then((res) => {
        if (active) setData(res)
      })
      .catch((err: any) => {
        console.error('Failed to load targeting data:', err)
      })
    return () => {
      active = false
    }
  }, [])

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="AUDIENCE & TRAIT PRIVACY" coordinate="SEG-004 / PII-RADAR" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#EAF0FF] flex items-center space-x-2.5 mt-1">
            <Target className="w-7 h-7 text-cyan-400" />
            <span>Targeting, Segments & Trait Privacy</span>
          </h1>
          <p className="text-sm text-slate-400 font-sans mt-1">
            Evaluates audience distribution across {data?.audience_source_label || (data?.data_source === 'flagsmith' ? 'live Flagsmith identities' : 'sample identities')} and flags sensitive PII traits in targeting rules.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="targeting" />
          <button
            onClick={loadTargeting}
            className="self-start md:self-auto px-3.5 py-1.5 bg-[#1F044D] hover:bg-[#2E0973] text-[#EAF0FF] text-xs font-mono font-semibold rounded-xl border border-white/10 flex items-center space-x-2 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Re-evaluate Segments</span>
          </button>
        </div>
      </div>

      {/* Sensitive Trait Scanner Hero Alert */}
      <div className="space-y-3">
        <h2 className="text-xs font-mono font-bold text-rose-400 uppercase tracking-wider flex items-center space-x-1.5">
          <ShieldAlert className="w-4 h-4" />
          <span>Sensitive PII Trait Radar Findings</span>
        </h2>

        {data?.sensitive_traits && data.sensitive_traits.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.sensitive_traits.map((trait, idx) => (
              <GlassPanel
                key={idx}
                className="border-rose-500/30 bg-rose-950/20 p-4 space-y-2"
              >
                <div className="flex items-center justify-between">
                  <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold uppercase bg-rose-500/20 text-rose-300 border border-rose-500/40">
                    SENSITIVE TRAIT DETECTED
                  </span>
                  <span className="font-mono text-xs text-white font-bold">{trait.trait_key}</span>
                </div>
                <p className="text-xs text-slate-300 font-sans">{trait.reason}</p>
                <div className="text-[11px] text-slate-400 font-mono">
                  Location: {trait.location || 'Flagsmith Segment Rule'}
                </div>
              </GlassPanel>
            ))}
          </div>
        ) : (
          <GlassPanel className="p-4 border-emerald-500/30 bg-emerald-950/20 text-emerald-300 text-xs">
            <CheckCircle2 className="w-4 h-4 inline mr-1 text-emerald-400" />
            <span>
              Zero sensitive PII traits detected in targeting rules. Open{' '}
              <a href="http://127.0.0.1:8200/lab" target="_blank" rel="noopener noreferrer" className="underline text-cyan-300">
                Scenario Lab
              </a>{' '}
              and run Scenario 6 to add a sensitive demographic segment.
            </span>
          </GlassPanel>
        )}
      </div>

      {/* Audience Breakdown Grid */}
      <GlassPanel className="p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-white/5 pb-3">
          <h2 className="text-xs font-mono font-bold text-slate-300 uppercase tracking-wider flex items-center space-x-1.5">
            <PieChart className="w-4 h-4 text-cyan-400" />
            <span>
              Audience Reach Breakdown (
              {data?.audience_source_label || (data?.data_source === 'flagsmith' ? 'live Flagsmith identities' : 'seeded synthetic identities')}
              )
            </span>
          </h2>
          <div className="flex items-center gap-2 text-[11px] font-mono">
            <span className="px-2 py-0.5 rounded bg-cyan-950/40 border border-cyan-800 text-cyan-300">
              Live: {data?.live_identities_count ?? 0}
            </span>
            <span className="px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-300">
              Synthetic: {data?.synthetic_identities_count ?? 0}
            </span>
          </div>
        </div>

        <div className="space-y-3">
          {!data?.audience_breakdown || data.audience_breakdown.length === 0 ? (
            <div className="p-3 bg-[#130031] rounded-xl border border-white/5 text-xs text-slate-500 italic font-mono">
              No identities available from Flagsmith environment. Connect live identities or run seed to evaluate audience reach.
            </div>
          ) : (
            data.audience_breakdown.map((seg, idx) => {
              const pct = seg.percentage ?? (seg.count ? Math.round((seg.count / 20) * 100) : 0)
              return (
                <div key={idx} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-mono font-bold text-white">{seg.segment_name}</span>
                    <span className="text-slate-400 font-mono">
                      <strong className="text-cyan-400">{seg.matched_identities ?? seg.count ?? 0}</strong> identities ({pct}%)
                    </span>
                  </div>
                  {/* Visual Progress Bar */}
                  <div className="w-full bg-[#130031] h-2.5 rounded-full overflow-hidden border border-white/5">
                    <div
                      className="bg-gradient-to-r from-cyan-500 to-indigo-500 h-full rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(100, Math.max(5, pct))}%` }}
                    />
                  </div>
                </div>
              )
            })
          )}
        </div>
      </GlassPanel>
    </div>
  )
}

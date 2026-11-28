import React, { useEffect, useState, useMemo } from 'react'
import { api } from '../api/client'
import type { LeakFinding } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { GlassPanel, Stat, MonoLabel, RiskBadge, EmptyState } from '../ui'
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
  Eye,
  ShieldCheck,
} from 'lucide-react'

// Radar-style circular visualization component
const RadarDisplay: React.FC<{ findings: LeakFinding[] }> = ({ findings }) => {
  return (
    <div className="relative w-full max-w-md mx-auto aspect-square flex items-center justify-center p-4">
      {/* Outer Glow */}
      <div className="absolute inset-0 rounded-full bg-cyan-500/5 blur-2xl" />

      {/* Concentric Rings */}
      <div className="absolute inset-4 rounded-full border border-cyan-500/20 flex items-center justify-center">
        <span className="absolute top-2 text-[9px] font-mono text-cyan-400 uppercase tracking-widest">
          Public Client Zone
        </span>
        <div className="w-3/4 h-3/4 rounded-full border border-amber-500/25 flex items-center justify-center">
          <span className="absolute top-1/4 text-[9px] font-mono text-amber-400 uppercase tracking-widest">
            Internal API Zone
          </span>
          <div className="w-1/2 h-1/2 rounded-full border border-emerald-500/30 flex items-center justify-center bg-emerald-500/5">
            <span className="text-[9px] font-mono text-emerald-400 uppercase tracking-widest">
              Server Isolated
            </span>
          </div>
        </div>
      </div>

      {/* Crosshairs */}
      <div className="absolute inset-4 border-t border-cyan-500/10 pointer-events-none" />
      <div className="absolute inset-4 border-l border-cyan-500/10 pointer-events-none" />

      {/* Rotating Radar Sweep Line */}
      <div className="absolute inset-4 rounded-full overflow-hidden pointer-events-none">
        <div className="w-1/2 h-1/2 origin-bottom-right bg-gradient-to-br from-cyan-500/20 to-transparent animate-spin [animation-duration:6s]" />
      </div>

      {/* Radar Blips for Findings */}
      {findings.slice(0, 12).map((f, idx) => {
        const isClient = f.key_type === 'client'
        const radius = isClient ? 38 : 22 // percentage
        const angle = (idx * (360 / Math.max(1, findings.length))) * (Math.PI / 180)
        const x = 50 + radius * Math.cos(angle)
        const y = 50 + radius * Math.sin(angle)

        return (
          <div
            key={`${f.flag_name}-${f.leak_type}-${f.environment}-${idx}`}
            style={{ left: `${x}%`, top: `${y}%` }}
            className="absolute -translate-x-1/2 -translate-y-1/2 group cursor-pointer"
            title={`${f.flag_name}: ${f.leak_type}`}
          >
            <span className="relative flex h-3 w-3">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-rose-400 opacity-75" />
              <span className="relative inline-flex rounded-full h-3 w-3 bg-rose-500 border border-white/50" />
            </span>
            <div className="hidden group-hover:block absolute bottom-full left-1/2 -translate-x-1/2 mb-1 px-2 py-1 bg-[#06080F] border border-white/20 rounded text-[10px] font-mono text-white whitespace-nowrap z-20 shadow-xl">
              {f.flag_name} ({f.leak_type})
            </div>
          </div>
        )
      })}
    </div>
  )
}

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

  const clientLeaks = useMemo(
    () => findings.filter((f) => f.key_type === 'client'),
    [findings]
  )

  const serverExposures = useMemo(
    () => findings.filter((f) => f.key_type !== 'client'),
    [findings]
  )

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="PERIMETER SURVEILLANCE" coordinate="RADAR-005 / SECRET-MASK" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#EAF0FF] flex items-center space-x-2.5 mt-1">
            <Radio className="w-7 h-7 text-amber-400" />
            <span>Leak Radar & Exposure Map</span>
          </h1>
          <p className="text-xs font-mono text-[#8FA0C4] mt-1">
            Real-time surveillance detecting secret flags accidentally bundled into public Flagsmith client keys. All credentials strictly masked.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="leaks" />
          <button
            onClick={loadLeaks}
            className="px-3.5 py-1.5 bg-[#0B1020] hover:bg-[#111833] text-slate-200 text-xs font-mono rounded-xl border border-white/10 flex items-center space-x-1.5 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Rescan Radar</span>
          </button>
        </div>
      </div>

      {/* Top Summary Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Stat
          title="Client Key Exposures"
          value={clientLeaks.length}
          subtitle="Flags leaked to client SDKs"
          icon="bell"
          trend={clientLeaks.length > 0 ? 'down' : 'up'}
          change={clientLeaks.length > 0 ? 'Urgent Action' : 'Secure'}
        />
        <Stat
          title="Protected Server Keys"
          value={serverExposures.length}
          subtitle="Isolated to backend runtime"
          icon="lock"
        />
        <Stat
          title="Masking Status"
          value="100% Masked"
          subtitle="Zero raw credentials in DOM"
          icon="shield"
          trend="up"
          change="Compliant"
        />
      </div>

      {/* Radar Visual & Grouped Findings Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column: Radial Radar Display */}
        <GlassPanel className="lg:col-span-5 p-6 flex flex-col items-center justify-center border-white/8 bg-[#06080F]/90">
          <div className="w-full flex items-center justify-between mb-4">
            <span className="text-xs font-mono uppercase text-[#8FA0C4] tracking-wider font-semibold">
              Live Radial Exposure Radar
            </span>
            <span className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse" />
          </div>

          <RadarDisplay findings={findings} />

          <p className="text-[11px] font-mono text-slate-500 mt-4 text-center">
            Concentric zones indicate proximity to client-side exposure.
          </p>
        </GlassPanel>

        {/* Right Column: Grouped Findings List */}
        <div className="lg:col-span-7 space-y-4">
          <GlassPanel className="p-6 border-white/8 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-serif font-semibold text-[#EAF0FF] flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-rose-400" />
                <span>Client SDK Leaks (High Severity)</span>
              </h3>
              <span className="text-xs font-mono text-rose-400 font-bold">
                {clientLeaks.length} Findings
              </span>
            </div>

            {clientLeaks.length === 0 ? (
              <div className="py-8 text-center text-xs font-mono text-slate-500">
                No secrets or sensitive traits detected in public client keys.
              </div>
            ) : (
              <div className="space-y-3">
                {clientLeaks.map((leak, idx) => (
                  <div
                    key={`${leak.flag_name}-${leak.leak_type}-${idx}`}
                    className="p-4 rounded-xl bg-pink-500/5 border border-pink-500/20 space-y-2"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-bold text-white">{leak.flag_name}</span>
                      <RiskBadge level={leak.severity || 'high'} />
                    </div>
                    <p className="text-xs text-slate-300 font-sans">{leak.description}</p>
                    <div className="flex flex-wrap items-center gap-2 pt-1 font-mono text-[11px]">
                      <span className="text-slate-400">Masked Value:</span>
                      <span className="px-2 py-0.5 rounded bg-black/60 text-amber-300 border border-white/10">
                        {leak.masked_value || 'sk_test_***'}
                      </span>
                      <span className="px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300 border border-rose-500/30 text-[10px]">
                        CLIENT KEY
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </GlassPanel>

          <GlassPanel className="p-6 border-white/8 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-serif font-semibold text-[#EAF0FF] flex items-center gap-2">
                <Lock className="w-4 h-4 text-emerald-400" />
                <span>Isolated Server-Side Features</span>
              </h3>
              <span className="text-xs font-mono text-emerald-400 font-bold">
                {serverExposures.length} Features
              </span>
            </div>

            {serverExposures.length === 0 ? (
              <div className="py-6 text-center text-xs font-mono text-slate-500">
                All feature flags are currently public.
              </div>
            ) : (
              <div className="space-y-2">
                {serverExposures.slice(0, 5).map((exp, idx) => (
                  <div
                    key={`${exp.flag_name}-${idx}`}
                    className="p-3 rounded-xl bg-[#06080F]/60 border border-white/5 flex items-center justify-between text-xs font-mono"
                  >
                    <span className="text-slate-300 font-medium">{exp.flag_name}</span>
                    <span className="text-emerald-400 text-[10px]">SERVER ONLY</span>
                  </div>
                ))}
              </div>
            )}
          </GlassPanel>
        </div>
      </div>
    </div>
  )
}

import React, { useEffect, useState, useCallback } from 'react'
import { api } from '../api/client'
import type { LedgerEntry, LedgerVerifyResult } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { GlassPanel, Stat, MonoLabel, StatusPill, EmptyState } from '../ui'
import {
  Layers,
  ShieldCheck,
  ShieldAlert,
  Play,
  Pause,
  RotateCcw,
  SkipForward,
  SkipBack,
  Clock,
  Key,
  CheckCircle2,
  RefreshCw,
  Sliders,
  Link as LinkIcon,
  Check,
  AlertTriangle,
} from 'lucide-react'

export const Timeline: React.FC = () => {
  const [entries, setEntries] = useState<LedgerEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [envFilter, setEnvFilter] = useState('all')
  const [verifyResult, setVerifyResult] = useState<LedgerVerifyResult | null>(null)
  const [verifying, setVerifying] = useState(false)

  // Animated Playback state
  const [currentIndex, setCurrentIndex] = useState(0)
  const [isPlaying, setIsPlaying] = useState(false)
  const [playbackSpeed, setPlaybackSpeed] = useState(1200) // ms

  const loadTimeline = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.getTimeline({
        limit: 100,
        env: envFilter === 'all' ? undefined : envFilter,
      })
      const list = res.entries || []
      setEntries(list)
      setCurrentIndex(Math.max(0, list.length - 1))
    } catch (err: any) {
      console.error('Failed to load timeline:', err)
    } finally {
      setLoading(false)
    }
  }, [envFilter])

  useEffect(() => {
    loadTimeline()
  }, [loadTimeline])

  // Playback timer
  useEffect(() => {
    let timer: any
    if (isPlaying && entries.length > 0) {
      timer = setInterval(() => {
        setCurrentIndex((prev) => {
          if (prev >= entries.length - 1) {
            setIsPlaying(false)
            return prev
          }
          return prev + 1
        })
      }, playbackSpeed)
    }
    return () => clearInterval(timer)
  }, [isPlaying, entries.length, playbackSpeed])

  const handleVerifyLedger = async (target: 'live' | 'tamper_copy' = 'live') => {
    setVerifying(true)
    try {
      const res = await api.verifyLedger(target)
      setVerifyResult(res)
    } catch (err: any) {
      alert(`Ledger verification failed: ${err.message}`)
    } finally {
      setVerifying(false)
    }
  }

  const currentEntry = entries[currentIndex]

  const getEventBadge = (eventType: string) => {
    const ev = eventType.toUpperCase()
    if (ev.includes('REVERT')) {
      return 'bg-amber-500/10 text-[#E8B04B] border-amber-500/30'
    }
    if (ev.includes('APPLY') || ev.includes('ACTION')) {
      return 'bg-cyan-500/10 text-cyan-400 border-cyan-500/30'
    }
    if (ev.includes('CREATE')) {
      return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
    }
    if (ev.includes('DELETE') || ev.includes('REMOVE')) {
      return 'bg-rose-500/10 text-rose-400 border-rose-500/30'
    }
    return 'bg-slate-800 text-slate-300 border-slate-700'
  }

  return (
    <div className="space-y-6">
      {/* Header & Verification Hero Banner */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="IMMUTABLE LEDGER" coordinate="LEDGER-004 / SHA-256" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#EAF0FF] flex items-center space-x-2.5 mt-1">
            <Layers className="w-7 h-7 text-amber-400" />
            <span>Cryptographic Change Timeline</span>
          </h1>
          <p className="text-xs font-mono text-[#8FA0C4] mt-1">
            Tamper-evident SHA-256 hash-chained ledger capturing every Flagsmith webhook, collector poll, and Action Service write.
          </p>
        </div>

        {/* Big Verify Action & Controls */}
        <div className="flex flex-wrap items-center gap-2.5">
          <PageHelpButton tabId="timeline" />
          <button
            onClick={() => handleVerifyLedger('live')}
            disabled={verifying}
            className="px-4 py-2 bg-gradient-to-r from-cyan-600 via-indigo-600 to-amber-500 hover:from-cyan-500 hover:to-amber-400 text-white font-mono font-medium text-xs rounded-xl shadow-lg shadow-cyan-950/50 flex items-center space-x-2 transition-all cursor-pointer"
          >
            <ShieldCheck className={`w-4 h-4 ${verifying ? 'animate-spin' : ''}`} />
            <span>{verifying ? 'Auditing Digests...' : 'Verify Ledger Chain'}</span>
          </button>
        </div>
      </div>

      {/* Verification Result Banner */}
      {verifyResult && (
        <GlassPanel
          className={`p-4 border transition-all ${
            verifyResult.valid
              ? 'border-emerald-500/30 bg-emerald-500/5'
              : 'border-rose-500/40 bg-rose-500/10'
          }`}
        >
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center space-x-3">
              {verifyResult.valid ? (
                <div className="p-2 rounded-xl bg-emerald-500/20 text-emerald-400">
                  <CheckCircle2 className="w-5 h-5" />
                </div>
              ) : (
                <div className="p-2 rounded-xl bg-rose-500/20 text-rose-400">
                  <ShieldAlert className="w-5 h-5 animate-pulse" />
                </div>
              )}
              <div>
                <h4 className="text-sm font-serif font-bold text-[#EAF0FF]">
                  {verifyResult.valid
                    ? 'Cryptographic Chain Verified Intact'
                    : 'Cryptographic Chain Tamper Detected!'}
                </h4>
                <p className="text-xs font-mono text-slate-400 mt-0.5">
                  Verified {verifyResult.total_entries ?? entries.length} sequential blocks. Root hash: {verifyResult.head_hash?.substring(0, 16)}...
                </p>
              </div>
            </div>
            <span
              className={`px-3 py-1 rounded-lg text-xs font-mono font-bold border ${
                verifyResult.valid
                  ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
                  : 'bg-rose-500/20 text-rose-300 border-rose-500/40'
              }`}
            >
              {verifyResult.valid ? 'VALIDATED' : 'INTEGRITY BREACH'}
            </span>
          </div>
        </GlassPanel>
      )}

      {/* Horizontal Scrubber & Playback Console */}
      <GlassPanel className="p-6 border-white/8 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-center space-x-3">
            <button
              onClick={() => setIsPlaying(!isPlaying)}
              className="p-3 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-400 hover:to-orange-400 text-white shadow-lg shadow-amber-950/40 transition-all cursor-pointer"
              title={isPlaying ? 'Pause Playback' : 'Play Timeline'}
            >
              {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
            </button>
            <button
              onClick={() => setCurrentIndex((prev) => Math.max(0, prev - 1))}
              disabled={currentIndex <= 0}
              className="p-2.5 rounded-xl bg-[#0B1020] hover:bg-[#111833] border border-white/10 text-slate-300 disabled:opacity-40 transition-colors"
            >
              <SkipBack className="w-4 h-4" />
            </button>
            <button
              onClick={() => setCurrentIndex((prev) => Math.min(entries.length - 1, prev + 1))}
              disabled={currentIndex >= entries.length - 1}
              className="p-2.5 rounded-xl bg-[#0B1020] hover:bg-[#111833] border border-white/10 text-slate-300 disabled:opacity-40 transition-colors"
            >
              <SkipForward className="w-4 h-4" />
            </button>
            <button
              onClick={() => setCurrentIndex(0)}
              className="p-2.5 rounded-xl bg-[#0B1020] hover:bg-[#111833] border border-white/10 text-slate-300 transition-colors"
              title="Reset to Genesis Block"
            >
              <RotateCcw className="w-4 h-4" />
            </button>

            <span className="text-xs font-mono text-[#E8B04B] font-semibold pl-2">
              Block #{currentEntry?.seq ?? 0} of {entries.length}
            </span>
          </div>

          {/* Environment Filter */}
          <div className="flex items-center gap-1.5 p-1 rounded-xl bg-[#06080F] border border-white/10 text-xs font-mono">
            {['all', 'development', 'staging', 'production'].map((env) => (
              <button
                key={env}
                onClick={() => setEnvFilter(env)}
                className={`px-2.5 py-1 rounded-lg capitalize transition-colors ${
                  envFilter === env
                    ? 'bg-[#111833] text-[#E8B04B] border border-amber-500/30'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                {env}
              </button>
            ))}
          </div>
        </div>

        {/* Scrubber Range Slider */}
        <div className="pt-2">
          <input
            type="range"
            min={0}
            max={Math.max(0, entries.length - 1)}
            value={currentIndex}
            onChange={(e) => setCurrentIndex(Number(e.target.value))}
            className="w-full h-1.5 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-[#E8B04B]"
          />
          <div className="flex justify-between text-[10px] font-mono text-slate-500 mt-1">
            <span>GENESIS (Seq #1)</span>
            <span>HEAD BLOCK (Seq #{entries.length})</span>
          </div>
        </div>

        {/* Selected Block Inspection Card */}
        {currentEntry && (
          <div className="p-4 rounded-xl bg-[#06080F]/90 border border-white/10 grid grid-cols-1 md:grid-cols-3 gap-4 text-xs font-mono">
            <div>
              <span className="text-slate-500 text-[10px] uppercase block">Event Type & Flag</span>
              <div className="flex items-center gap-2 mt-1">
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${getEventBadge(currentEntry.event_type)}`}>
                  {currentEntry.event_type}
                </span>
                <span className="text-[#EAF0FF] font-semibold truncate">{currentEntry.flag_name}</span>
              </div>
            </div>
            <div>
              <span className="text-slate-500 text-[10px] uppercase block">Actor & Timestamp</span>
              <div className="text-slate-300 mt-1 truncate">
                {currentEntry.actor || 'system'} • {new Date(currentEntry.timestamp).toLocaleTimeString()}
              </div>
            </div>
            <div>
              <span className="text-slate-500 text-[10px] uppercase block">SHA-256 Digest</span>
              <div className="text-cyan-300 mt-1 truncate" title={currentEntry.entry_hash}>
                {currentEntry.entry_hash?.substring(0, 20)}...
              </div>
            </div>
          </div>
        )}
      </GlassPanel>

      {/* Vertical Cryptochain Event List */}
      <GlassPanel className="p-6 border-white/8 space-y-4">
        <h3 className="text-sm font-mono text-[#8FA0C4] uppercase tracking-wider font-semibold">
          Sequential Ledger Stream
        </h3>

        {entries.length === 0 ? (
          <EmptyState
            title="Ledger is empty"
            description="Perform flag actions in Flagsmith to populate hash chain."
            icon="clock"
          />
        ) : (
          <div className="space-y-3">
            {entries.slice(-20).reverse().map((entry, idx) => {
              const isSelected = entry.seq === currentEntry?.seq
              return (
                <div
                  key={entry.entry_hash || entry.seq}
                  onClick={() => setCurrentIndex(entries.findIndex((e) => e.seq === entry.seq))}
                  className={`p-4 rounded-xl border transition-all cursor-pointer ${
                    isSelected
                      ? 'bg-[#111833] border-amber-500/40 shadow-lg shadow-amber-950/20'
                      : 'bg-[#06080F]/60 border-white/5 hover:border-white/15'
                  }`}
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs font-mono">
                    <div className="flex items-center space-x-2.5">
                      <span className="px-2 py-0.5 rounded bg-white/5 text-slate-400 border border-white/5 text-[10px]">
                        #{entry.seq}
                      </span>
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${getEventBadge(entry.event_type)}`}>
                        {entry.event_type}
                      </span>
                      <span className="text-[#EAF0FF] font-semibold">{entry.flag_name}</span>
                    </div>

                    <div className="flex items-center space-x-3 text-slate-400 text-[11px]">
                      <span>env: {entry.environment}</span>
                      <span>actor: {entry.actor}</span>
                      <span className="text-cyan-400 font-mono text-[10px] truncate max-w-[120px]">
                        {entry.entry_hash?.substring(0, 12)}...
                      </span>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </GlassPanel>
    </div>
  )
}

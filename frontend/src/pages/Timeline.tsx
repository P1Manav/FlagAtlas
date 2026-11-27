import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { LedgerEntry, LedgerVerifyResult } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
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
  const [playbackSpeed, setPlaybackSpeed] = useState(1500) // ms

  const loadTimeline = async () => {
    setLoading(true)
    try {
      const res = await api.getTimeline({
        limit: 100,
        env: envFilter === 'all' ? undefined : envFilter,
      })
      setEntries(res.entries || [])
      setCurrentIndex(Math.max(0, (res.entries || []).length - 1))
    } catch (err: any) {
      console.error('Failed to load timeline:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadTimeline()
  }, [envFilter])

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

  return (
    <div className="space-y-6">
      {/* Header & Verification Hero Banner */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <Layers className="w-6 h-6 text-cyan-400" />
            <span>Cryptographic Change Timeline</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Immutable SHA-256 hash-chained ledger of all Flagsmith state changes and policy enforcements.
          </p>
        </div>

        {/* Verify Ledger Chain Buttons & Help */}
        <div className="flex flex-wrap items-center gap-2">
          <PageHelpButton tabId="timeline" />
          <button
            onClick={() => handleVerifyLedger('tamper_copy')}
            disabled={verifying}
            title="Verify the Scenario 8 tampered DB copy (.runtime/flagatlas_tamper_copy.db)"
            className="px-3 py-2 bg-slate-800 hover:bg-slate-700 text-amber-300 font-semibold text-xs rounded-lg border border-amber-700/60 transition flex items-center space-x-1.5"
          >
            <ShieldAlert className="w-4 h-4" />
            <span>Verify Tamper Copy</span>
          </button>
          <button
            onClick={() => handleVerifyLedger('live')}
            disabled={verifying}
            className="px-4 py-2 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white font-semibold text-xs rounded-lg shadow-lg shadow-emerald-950 transition flex items-center space-x-2"
          >
            <ShieldCheck className={`w-4 h-4 ${verifying ? 'animate-spin' : ''}`} />
            <span>{verifying ? 'Verifying Hashes...' : 'Verify Ledger Chain'}</span>
          </button>
        </div>
      </div>

      {/* Verification Result Callout */}
      {verifyResult && (
        <div
          className={`p-4 rounded-xl border ${
            verifyResult.valid
              ? 'bg-emerald-950/40 border-emerald-800 text-emerald-200'
              : 'bg-rose-950/50 border-rose-800 text-rose-200'
          }`}
        >
          <div className="flex items-center space-x-2 font-bold text-sm mb-1">
            {verifyResult.valid ? (
              <CheckCircle2 className="w-5 h-5 text-emerald-400" />
            ) : (
              <ShieldAlert className="w-5 h-5 text-rose-400" />
            )}
            <span>
              {verifyResult.valid
                ? 'Cryptographic Chain Integrity Verified (SHA-256 Valid)'
                : 'Ledger Tamper Detected!'}
            </span>
          </div>
          <p className="text-xs opacity-90">{verifyResult.message}</p>
          <div className="mt-2 grid grid-cols-1 md:grid-cols-3 gap-2 text-xs font-mono bg-slate-950/60 p-2.5 rounded border border-emerald-900/40">
            <div>
              <span className="text-slate-500 block text-[10px]">TOTAL ENTRIES</span>
              <span className="text-white font-bold">{verifyResult.total_entries} blocks</span>
            </div>
            <div className="truncate">
              <span className="text-slate-500 block text-[10px]">GENESIS HASH</span>
              <span className="text-cyan-300">{verifyResult.genesis_hash.substring(0, 16)}...</span>
            </div>
            <div className="truncate">
              <span className="text-slate-500 block text-[10px]">HEAD HASH</span>
              <span className="text-amber-300">{verifyResult.head_hash.substring(0, 16)}...</span>
            </div>
          </div>
        </div>
      )}

      {/* Interactive Playback Control Bar */}
      <div className="bg-slate-900 p-4 rounded-xl border border-slate-800 space-y-3">
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3">
          {/* Controls: Prev, Play/Pause, Next */}
          <div className="flex items-center space-x-2">
            <button
              onClick={() => {
                setIsPlaying(false)
                setCurrentIndex(0)
              }}
              title="Reset to Genesis"
              className="p-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 transition"
            >
              <RotateCcw className="w-4 h-4" />
            </button>
            <button
              onClick={() => {
                setIsPlaying(false)
                setCurrentIndex((prev) => Math.max(0, prev - 1))
              }}
              title="Step Backward"
              className="p-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 transition"
            >
              <SkipBack className="w-4 h-4" />
            </button>
            <button
              onClick={() => setIsPlaying(!isPlaying)}
              className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold text-xs flex items-center space-x-1.5 transition shadow"
            >
              {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
              <span>{isPlaying ? 'Pause' : 'Play Timeline'}</span>
            </button>
            <button
              onClick={() => {
                setIsPlaying(false)
                setCurrentIndex((prev) => Math.min(entries.length - 1, prev + 1))
              }}
              title="Step Forward"
              className="p-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 transition"
            >
              <SkipForward className="w-4 h-4" />
            </button>
          </div>

          {/* Current Event Counter */}
          <div className="text-xs font-mono text-slate-400">
            Event <strong className="text-cyan-400">{currentIndex + 1}</strong> of{' '}
            <strong className="text-white">{entries.length}</strong>
          </div>

          {/* Environment Filter */}
          <div className="flex items-center space-x-2">
            <select
              value={envFilter}
              onChange={(e) => setEnvFilter(e.target.value)}
              className="px-3 py-1.5 bg-slate-950 border border-slate-700 rounded-md text-xs text-slate-100 focus:outline-none focus:border-cyan-500"
            >
              <option value="all">All Environments</option>
              <option value="development">development</option>
              <option value="staging">staging</option>
              <option value="production">production</option>
            </select>
          </div>
        </div>

        {/* Scrub Bar Slider */}
        {entries.length > 0 && (
          <div className="pt-2">
            <input
              type="range"
              min={0}
              max={entries.length - 1}
              value={currentIndex}
              onChange={(e) => {
                setIsPlaying(false)
                setCurrentIndex(Number(e.target.value))
              }}
              className="w-full accent-cyan-500 bg-slate-950 cursor-pointer h-2 rounded-lg"
            />
          </div>
        )}
      </div>

      {/* Hero Focused Event Box */}
      {currentEntry && (
        <div className="bg-slate-900 border-2 border-cyan-800/80 rounded-xl p-5 shadow-2xl relative overflow-hidden">
          <div className="absolute top-0 right-0 bg-cyan-600 text-white font-mono font-bold text-xs px-3 py-1 rounded-bl-lg">
            SEQUENCE #{currentEntry.seq}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <div className="flex items-center space-x-2 mb-2">
                <span className="text-xs font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-cyan-950 text-cyan-300 border border-cyan-800">
                  {currentEntry.environment}
                </span>
                <span className="text-xs font-mono text-slate-400">
                  {new Date(currentEntry.timestamp).toLocaleString()}
                </span>
              </div>
              <h3 className="text-xl font-bold font-mono text-white mb-1">
                {currentEntry.flag_name}
              </h3>
              <div className="text-sm text-cyan-300 font-semibold mb-2">
                Action: {currentEntry.event_type}
              </div>
              <div className="text-xs text-slate-400">
                Actor: <span className="font-mono text-slate-200">@{currentEntry.actor}</span>
              </div>
            </div>

            {/* Cryptographic Linkage Info */}
            <div className="bg-slate-950 p-3 rounded-lg border border-slate-800 font-mono text-xs space-y-2">
              <div>
                <span className="text-slate-500 block text-[10px]">PREVIOUS BLOCK HASH (prev_hash)</span>
                <span className="text-slate-400 break-all">{currentEntry.prev_hash}</span>
              </div>
              <div>
                <span className="text-slate-500 block text-[10px]">ENTRY CRYPTO HASH (entry_hash)</span>
                <span className="text-emerald-400 break-all font-semibold">{currentEntry.entry_hash}</span>
              </div>
              {currentEntry.details && (
                <div>
                  <span className="text-slate-500 block text-[10px]">AUDIT PAYLOAD / DETAILS</span>
                  <pre className="text-[11px] text-amber-200/90 overflow-x-auto bg-slate-900 p-1.5 rounded mt-0.5">
                    {JSON.stringify(currentEntry.details, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Timeline Event History List */}
      <div className="bg-slate-900 rounded-xl border border-slate-800 p-4">
        <h3 className="text-sm font-semibold text-slate-300 uppercase tracking-wider mb-3">
          Chronological Event Log
        </h3>
        <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
          {entries.map((entry, idx) => {
            const isSelected = idx === currentIndex
            return (
              <div
                key={entry.seq}
                onClick={() => {
                  setIsPlaying(false)
                  setCurrentIndex(idx)
                }}
                className={`p-3 rounded-lg border transition cursor-pointer font-mono text-xs flex items-center justify-between ${
                  isSelected
                    ? 'bg-slate-800 border-cyan-500 text-white shadow'
                    : 'bg-slate-950/70 border-slate-800 text-slate-400 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center space-x-3">
                  <span className="text-cyan-400 font-bold">#{entry.seq}</span>
                  <span className="px-1.5 py-0.5 rounded text-[10px] bg-slate-900 border border-slate-700 uppercase">
                    {entry.environment}
                  </span>
                  <span className="text-white font-semibold">{entry.flag_name}</span>
                  <span className="text-slate-400">{entry.event_type}</span>
                </div>
                <div className="text-[11px] text-slate-500">
                  {new Date(entry.timestamp).toLocaleTimeString()}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}

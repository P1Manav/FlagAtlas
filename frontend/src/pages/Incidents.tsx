import React, { useEffect, useState, useRef } from 'react'
import { api } from '../api/client'
import type {
  Incident,
  IncidentTimelineBucket,
  IncidentTimelineEvent,
  IncidentTimelineResponse,
} from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import {
  Flame,
  AlertTriangle,
  RotateCcw,
  Clock,
  Activity,
  CheckCircle2,
  RefreshCw,
  ArrowRight,
  ShieldAlert,
  Play,
  Pause,
  SkipBack,
  SkipForward,
  Layers,
  Sliders,
  TrendingUp,
  Info,
  Code2,
} from 'lucide-react'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ReferenceLine,
} from 'recharts'

interface IncidentsProps {
  onProposeRollback: (flagName: string, env: string, targetEnabled: boolean, reason: string) => void
}

export const Incidents: React.FC<IncidentsProps> = ({ onProposeRollback }) => {
  const [activeTab, setActiveTab] = useState<'replay' | 'stream'>('replay')
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [timeline, setTimeline] = useState<IncidentTimelineResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [envFilter, setEnvFilter] = useState('all')
  const [bucketSize, setBucketSize] = useState('1m')

  // Scrubber playback state
  const [currentEventIndex, setCurrentEventIndex] = useState(0)
  const [isPlaying, setIsPlaying] = useState(false)
  const [playbackSpeed, setPlaybackSpeed] = useState(1500) // ms per step

  const loadData = async () => {
    setLoading(true)
    try {
      const [incRes, timeRes] = await Promise.all([
        api.getIncidents(),
        api.getIncidentTimeline({ env: envFilter, bucket: bucketSize }),
      ])
      setIncidents(incRes.incidents || [])
      setTimeline(timeRes)
      if (timeRes.events && timeRes.events.length > 0) {
        setCurrentEventIndex(Math.max(0, timeRes.events.length - 1))
      }
    } catch (err: any) {
      console.error('Failed to load incident data:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [envFilter, bucketSize])

  // Playback timer
  useEffect(() => {
    let timer: any
    const events = timeline?.events || []
    if (isPlaying && events.length > 0) {
      timer = setInterval(() => {
        setCurrentEventIndex((prev) => {
          if (prev >= events.length - 1) {
            setIsPlaying(false)
            return prev
          }
          return prev + 1
        })
      }, playbackSpeed)
    }
    return () => clearInterval(timer)
  }, [isPlaying, timeline?.events, playbackSpeed])

  const events = timeline?.events || []
  const buckets = timeline?.buckets || []
  const currentEvent: IncidentTimelineEvent | undefined = events[currentEventIndex]

  // Find bucket corresponding to current event or find bucket index
  const activeBucket = currentEvent
    ? buckets.find((b) => {
        const evTime = new Date(currentEvent.timestamp).getTime()
        const bTime = new Date(b.timestamp).getTime()
        const bSec = (timeline?.time_range?.bucket_seconds || 60) * 1000
        return evTime >= bTime && evTime < bTime + bSec
      }) || buckets[buckets.length - 1]
    : buckets[buckets.length - 1]

  // Custom Chart Tooltip
  const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
      const data: IncidentTimelineBucket = payload[0].payload
      return (
        <div className="bg-slate-950 border border-slate-700 p-3 rounded-lg shadow-2xl text-xs space-y-1.5 min-w-[200px]">
          <div className="font-mono text-cyan-400 font-bold border-b border-slate-800 pb-1">
            Time: {data.time_label} ({new Date(data.timestamp).toLocaleTimeString()})
          </div>
          <div className="flex items-center justify-between text-slate-300">
            <span>Errors:</span>
            <strong className="text-rose-400 font-mono text-sm">{data.error_count}</strong>
          </div>
          {data.flag_changes && data.flag_changes.length > 0 && (
            <div className="pt-1 border-t border-slate-800">
              <span className="text-[10px] uppercase font-bold text-cyan-300 block mb-0.5">
                Flag Changes ({data.flag_changes.length}):
              </span>
              {data.flag_changes.map((fc, i) => (
                <div key={i} className="font-mono text-[11px] text-cyan-200">
                  {fc.flag_name} <span className="text-slate-400">({fc.event_type})</span>
                </div>
              ))}
            </div>
          )}
          {data.policy_violations && data.policy_violations.length > 0 && (
            <div className="pt-1 border-t border-slate-800">
              <span className="text-[10px] uppercase font-bold text-amber-300 block mb-0.5">
                Policy Violations ({data.policy_violations.length}):
              </span>
              {data.policy_violations.map((pv, i) => (
                <div key={i} className="font-mono text-[11px] text-amber-200">
                  {pv.rule_name}
                </div>
              ))}
            </div>
          )}
        </div>
      )
    }
    return null
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <Flame className="w-6 h-6 text-rose-500" />
            <span>Incident Correlation & Root Cause Replay</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Unified incident timeline aligning production error surges with cryptographic ledger flag modifications and policy enforcements.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="incidents" />
          <button
            onClick={loadData}
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Correlation, not causation Honest Disclaimer Banner */}
      <div className="p-3.5 bg-slate-900/90 border border-amber-600/50 rounded-xl flex items-start space-x-3 text-xs shadow-lg">
        <Info className="w-5 h-5 text-amber-400 flex-shrink-0 mt-0.5" />
        <div className="space-y-0.5">
          <span className="font-bold text-amber-300 uppercase tracking-wider text-[10px]">
            Correlation, Not Causation Notice
          </span>
          <p className="text-slate-300 leading-relaxed">
            {timeline?.correlation_disclaimer ||
              'All suspect rankings represent statistical, AST-derived, and temporal correlations, not definitive causality. Flags changed in proximity to errors provide investigative leads for operators.'}
          </p>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="flex border-b border-slate-800 space-x-4">
        <button
          onClick={() => setActiveTab('replay')}
          className={`pb-2.5 px-1 font-semibold text-sm flex items-center space-x-2 border-b-2 transition ${
            activeTab === 'replay'
              ? 'border-cyan-400 text-cyan-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Play className="w-4 h-4" />
          <span>Incident Replay (Timeline & Correlator)</span>
        </button>
        <button
          onClick={() => setActiveTab('stream')}
          className={`pb-2.5 px-1 font-semibold text-sm flex items-center space-x-2 border-b-2 transition ${
            activeTab === 'stream'
              ? 'border-rose-400 text-rose-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Flame className="w-4 h-4" />
          <span>Active Incidents Stream ({incidents.length})</span>
        </button>
      </div>

      {/* TAB 1: INCIDENT REPLAY VIEW */}
      {activeTab === 'replay' && (
        <div className="space-y-6">
          {/* Summary KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-slate-900 p-4 rounded-xl border border-slate-800">
              <span className="text-slate-500 block text-[10px] uppercase font-bold flex items-center space-x-1">
                <Flame className="w-3.5 h-3.5 text-rose-400" />
                <span>Total Errors in Window</span>
              </span>
              <span className="text-2xl font-bold font-mono text-rose-400 mt-1 block">
                {timeline?.total_errors || 0}
              </span>
              <span className="text-[11px] text-slate-500 mt-0.5 block">Reported service exceptions</span>
            </div>

            <div className="bg-slate-900 p-4 rounded-xl border border-slate-800">
              <span className="text-slate-500 block text-[10px] uppercase font-bold flex items-center space-x-1">
                <Layers className="w-3.5 h-3.5 text-cyan-400" />
                <span>Flag Changes</span>
              </span>
              <span className="text-2xl font-bold font-mono text-cyan-400 mt-1 block">
                {timeline?.total_flag_changes || 0}
              </span>
              <span className="text-[11px] text-slate-500 mt-0.5 block">Ledger state mutations</span>
            </div>

            <div className="bg-slate-900 p-4 rounded-xl border border-slate-800">
              <span className="text-slate-500 block text-[10px] uppercase font-bold flex items-center space-x-1">
                <ShieldAlert className="w-3.5 h-3.5 text-amber-400" />
                <span>Policy Violations</span>
              </span>
              <span className="text-2xl font-bold font-mono text-amber-400 mt-1 block">
                {timeline?.total_violations || 0}
              </span>
              <span className="text-[11px] text-slate-500 mt-0.5 block">Automated rule triggers</span>
            </div>

            <div className="bg-slate-900 p-4 rounded-xl border border-slate-800">
              <span className="text-slate-500 block text-[10px] uppercase font-bold flex items-center space-x-1">
                <Activity className="w-3.5 h-3.5 text-emerald-400" />
                <span>Top Suspect Correlation</span>
              </span>
              {timeline?.suspect_summary ? (
                <div>
                  <span className="text-base font-bold font-mono text-white mt-1 block truncate">
                    {timeline.suspect_summary.flag_name}
                  </span>
                  <span className="text-[11px] text-emerald-400 font-semibold block">
                    Confidence: {Math.round(timeline.suspect_summary.confidence * 100)}%
                  </span>
                </div>
              ) : (
                <div className="mt-1 text-xs text-slate-500 italic">No suspect flags correlated</div>
              )}
            </div>
          </div>

          {/* Interactive Playback Control Bar */}
          <div className="bg-slate-900 p-4 rounded-xl border border-slate-800 space-y-3">
            <div className="flex flex-col sm:flex-row items-center justify-between gap-3">
              {/* Controls: Prev, Play/Pause, Next, Reset */}
              <div className="flex items-center space-x-2">
                <button
                  onClick={() => {
                    setIsPlaying(false)
                    setCurrentEventIndex(0)
                  }}
                  title="Reset to Earliest Event"
                  className="p-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 transition"
                >
                  <RotateCcw className="w-4 h-4" />
                </button>
                <button
                  onClick={() => {
                    setIsPlaying(false)
                    setCurrentEventIndex((prev) => Math.max(0, prev - 1))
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
                    setCurrentEventIndex((prev) => Math.min(events.length - 1, prev + 1))
                  }}
                  title="Step Forward"
                  className="p-2 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 transition"
                >
                  <SkipForward className="w-4 h-4" />
                </button>
              </div>

              {/* Event Scrubber Display Info */}
              <div className="text-xs font-mono text-slate-300 text-center sm:text-left">
                {events.length > 0 ? (
                  <span>
                    Event <strong className="text-cyan-400">{currentEventIndex + 1}</strong> of{' '}
                    <strong className="text-white">{events.length}</strong>:{' '}
                    <span className="text-amber-300 font-bold">{currentEvent?.summary}</span>
                  </span>
                ) : (
                  <span className="text-slate-500 italic">No discrete events recorded in window</span>
                )}
              </div>

              {/* Filters: Speed, Bucket, Environment */}
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={playbackSpeed}
                  onChange={(e) => setPlaybackSpeed(Number(e.target.value))}
                  className="px-2.5 py-1.5 bg-slate-950 border border-slate-700 rounded text-xs text-slate-200 focus:outline-none"
                  title="Playback speed"
                >
                  <option value={2500}>0.5x Speed</option>
                  <option value={1500}>1.0x Speed</option>
                  <option value={750}>2.0x Speed</option>
                </select>

                <select
                  value={bucketSize}
                  onChange={(e) => setBucketSize(e.target.value)}
                  className="px-2.5 py-1.5 bg-slate-950 border border-slate-700 rounded text-xs text-slate-200 focus:outline-none"
                  title="Bucket interval"
                >
                  <option value="1m">1m Buckets</option>
                  <option value="5m">5m Buckets</option>
                  <option value="10m">10m Buckets</option>
                  <option value="15m">15m Buckets</option>
                </select>

                <select
                  value={envFilter}
                  onChange={(e) => setEnvFilter(e.target.value)}
                  className="px-2.5 py-1.5 bg-slate-950 border border-slate-700 rounded text-xs text-slate-200 focus:outline-none"
                  title="Environment filter"
                >
                  <option value="all">All Environments</option>
                  <option value="production">production</option>
                  <option value="staging">staging</option>
                  <option value="development">development</option>
                </select>
              </div>
            </div>

            {/* Range Scrubber Slider */}
            {events.length > 0 && (
              <div className="pt-2">
                <input
                  type="range"
                  min={0}
                  max={events.length - 1}
                  value={currentEventIndex}
                  onChange={(e) => {
                    setIsPlaying(false)
                    setCurrentEventIndex(Number(e.target.value))
                  }}
                  className="w-full accent-cyan-500 bg-slate-950 cursor-pointer h-2 rounded-lg"
                />
              </div>
            )}
          </div>

          {/* Recharts Error Rate Chart with Flag-Change Markers */}
          <div className="bg-slate-900 p-5 rounded-xl border border-slate-800 shadow-xl space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-slate-800 pb-3">
              <div className="flex items-center space-x-2">
                <TrendingUp className="w-5 h-5 text-rose-500" />
                <h2 className="text-base font-bold text-white">
                  Error Surge Rate & Flag Change Markers
                </h2>
              </div>
              <div className="flex items-center space-x-4 text-[11px] font-mono">
                <span className="flex items-center space-x-1 text-rose-400">
                  <span className="w-2.5 h-2.5 bg-rose-500 rounded-sm inline-block" />
                  <span>Error Volume</span>
                </span>
                <span className="flex items-center space-x-1 text-cyan-400">
                  <span className="w-2.5 h-2.5 bg-cyan-500 rounded-sm inline-block" />
                  <span>Flag Change Event</span>
                </span>
                <span className="flex items-center space-x-1 text-amber-400">
                  <span className="w-2.5 h-2.5 bg-amber-500 rounded-sm inline-block" />
                  <span>Policy Violation</span>
                </span>
              </div>
            </div>

            {buckets.length === 0 ? (
              <div className="h-64 flex items-center justify-center text-slate-500 text-xs">
                No telemetry time-series data available for the selected window.
              </div>
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart
                    data={buckets}
                    onClick={(state) => {
                      if (state && typeof state.activeTooltipIndex === 'number' && state.activeTooltipIndex >= 0) {
                        const targetBucket = buckets[state.activeTooltipIndex]
                        if (targetBucket && events.length > 0) {
                          // Find closest event to clicked bucket
                          const bTime = new Date(targetBucket.timestamp).getTime()
                          let closestIdx = 0
                          let minDiff = Infinity
                          events.forEach((ev, idx) => {
                            const diff = Math.abs(new Date(ev.timestamp).getTime() - bTime)
                            if (diff < minDiff) {
                              minDiff = diff
                              closestIdx = idx
                            }
                          })
                          setCurrentEventIndex(closestIdx)
                        }
                      }
                    }}
                    margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient id="errorGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.7} />
                        <stop offset="95%" stopColor="#f43f5e" stopOpacity={0.05} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis
                      dataKey="time_label"
                      stroke="#475569"
                      tick={{ fill: '#94a3b8', fontSize: 10 }}
                    />
                    <YAxis
                      stroke="#475569"
                      tick={{ fill: '#94a3b8', fontSize: 10 }}
                      allowDecimals={false}
                    />
                    <Tooltip content={<CustomTooltip />} />
                    <Area
                      type="monotone"
                      dataKey="error_count"
                      stroke="#f43f5e"
                      strokeWidth={2}
                      fillOpacity={1}
                      fill="url(#errorGradient)"
                    />
                    {/* Render Flag Change Reference Markers */}
                    {buckets
                      .filter((b) => b.has_flag_change)
                      .map((b, i) => (
                        <ReferenceLine
                          key={`flag_${i}`}
                          x={b.time_label}
                          stroke="#06b6d4"
                          strokeDasharray="3 3"
                          strokeWidth={2}
                          label={{
                            value: 'FLAG',
                            fill: '#22d3ee',
                            fontSize: 9,
                            position: 'top',
                            fontWeight: 'bold',
                          }}
                        />
                      ))}
                    {/* Render Policy Violation Markers */}
                    {buckets
                      .filter((b) => b.has_violation)
                      .map((b, i) => (
                        <ReferenceLine
                          key={`viol_${i}`}
                          x={b.time_label}
                          stroke="#f59e0b"
                          strokeDasharray="2 2"
                          strokeWidth={2}
                        />
                      ))}
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Scrubber Focused Event Inspector & Correlated Suspects */}
          {currentEvent && (
            <div className="bg-slate-900 rounded-xl border-2 border-cyan-800/80 p-5 shadow-2xl space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-slate-800 pb-3">
                <div className="flex items-center space-x-2">
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                      currentEvent.type === 'incident'
                        ? 'bg-rose-950 text-rose-300 border border-rose-800'
                        : currentEvent.type === 'flag_change'
                        ? 'bg-cyan-950 text-cyan-300 border border-cyan-800'
                        : 'bg-amber-950 text-amber-300 border border-amber-800'
                    }`}
                  >
                    {currentEvent.type.replace('_', ' ')}
                  </span>
                  <span className="font-bold text-white text-base">{currentEvent.summary}</span>
                </div>

                <div className="flex items-center space-x-2 text-xs text-slate-400 font-mono">
                  <Clock className="w-3.5 h-3.5" />
                  <span>{new Date(currentEvent.timestamp).toLocaleString()}</span>
                </div>
              </div>

              {/* Event Context Specifics */}
              {currentEvent.type === 'incident' ? (
                <div className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                    <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                      <span className="text-slate-500 block text-[10px] uppercase font-bold">
                        Affected Endpoint
                      </span>
                      <span className="font-mono text-cyan-300 font-bold">
                        {currentEvent.endpoint}
                      </span>
                    </div>
                    <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                      <span className="text-slate-500 block text-[10px] uppercase font-bold">
                        HTTP Status Code
                      </span>
                      <span className="font-mono text-rose-400 font-bold">
                        {currentEvent.status_code || 500} Error
                      </span>
                    </div>
                    <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                      <span className="text-slate-500 block text-[10px] uppercase font-bold">
                        Reporting Service
                      </span>
                      <span className="font-mono text-slate-200">{currentEvent.service}</span>
                    </div>
                  </div>

                  <div className="p-3 bg-slate-950 rounded border border-slate-800 text-xs">
                    <span className="text-slate-500 block text-[10px] uppercase font-bold mb-1">
                      Exception Message
                    </span>
                    <p className="font-mono text-rose-300">{currentEvent.message}</p>
                  </div>

                  {/* Correlated Suspect Flags Ranking for this Incident */}
                  <div className="space-y-2">
                    <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider flex items-center space-x-1.5">
                      <Activity className="w-4 h-4 text-amber-400" />
                      <span>Correlated Suspect Flags (AST Callgraph + Temporal Proximity)</span>
                    </h3>

                    <div className="space-y-2">
                      {currentEvent.suspect_flags && currentEvent.suspect_flags.length > 0 ? (
                        currentEvent.suspect_flags.map((suspect: any, idx: number) => (
                          <div
                            key={idx}
                            className="p-3 bg-slate-950 rounded-lg border border-slate-800 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 text-xs"
                          >
                            <div className="space-y-1">
                              <div className="flex items-center space-x-2">
                                <span className="font-mono font-bold text-white text-sm">
                                  {suspect.flag_name}
                                </span>
                                <span className="px-1.5 py-0.5 rounded bg-amber-950 text-amber-300 text-[10px] font-bold border border-amber-800">
                                  Confidence: {Math.round((suspect.confidence || suspect.score || 0.5) * 100)}%
                                </span>
                              </div>
                              <p className="text-slate-400 text-[11px]">
                                {suspect.correlation_note || suspect.reason}
                              </p>
                              <div className="font-mono text-[10px] text-slate-500 flex items-center space-x-1">
                                <Code2 className="w-3 h-3 text-slate-400" />
                                {suspect.code_ref || (suspect.file && suspect.line) ? (
                                  <span>
                                    AST Reference:{' '}
                                    <strong className="text-cyan-400">
                                      {suspect.code_ref?.file || suspect.file}:
                                      {suspect.code_ref?.line || suspect.line}
                                    </strong>{' '}
                                    ({suspect.code_ref?.function || suspect.function || 'handler'})
                                  </span>
                                ) : (
                                  <span className="text-slate-600 italic">no code match</span>
                                )}
                              </div>
                            </div>

                            {/* Rollback Proposal Action Service Trigger */}
                            <button
                              onClick={() =>
                                onProposeRollback(
                                  suspect.flag_name,
                                  currentEvent.environment || 'production',
                                  false,
                                  `Emergency incident rollback for ${currentEvent.id}`
                                )
                              }
                              className="self-start sm:self-center px-3 py-1.5 bg-gradient-to-r from-rose-600 to-amber-600 hover:from-rose-500 hover:to-amber-500 text-white font-semibold rounded text-xs transition flex items-center space-x-1.5 shadow"
                            >
                              <RotateCcw className="w-3.5 h-3.5" />
                              <span>Propose Rollback in Action Service</span>
                            </button>
                          </div>
                        ))
                      ) : (
                        <div className="p-3 bg-slate-950 rounded border border-slate-800 text-xs text-slate-500 italic">
                          No suspect flags correlated within 60 minutes or AST callgraph path.
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ) : currentEvent.type === 'flag_change' ? (
                <div className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                    <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                      <span className="text-slate-500 block text-[10px] uppercase font-bold">
                        Target Flag
                      </span>
                      <span className="font-mono text-cyan-300 font-bold">
                        {currentEvent.flag_name}
                      </span>
                    </div>
                    <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                      <span className="text-slate-500 block text-[10px] uppercase font-bold">
                        Event Type & Actor
                      </span>
                      <span className="font-mono text-slate-200">
                        {currentEvent.event_type} by {currentEvent.actor || 'system'}
                      </span>
                    </div>
                    <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                      <span className="text-slate-500 block text-[10px] uppercase font-bold">
                        Environment
                      </span>
                      <span className="font-mono text-amber-400 font-bold">
                        {currentEvent.environment || 'all'}
                      </span>
                    </div>
                  </div>

                  {currentEvent.details && Object.keys(currentEvent.details).length > 0 && (
                    <div className="p-3 bg-slate-950 rounded border border-slate-800 text-xs font-mono">
                      <span className="text-slate-500 block text-[10px] uppercase font-bold mb-1">
                        Ledger Mutation Payload
                      </span>
                      <pre className="text-slate-300 overflow-x-auto whitespace-pre-wrap max-h-36">
                        {JSON.stringify(currentEvent.details, null, 2)}
                      </pre>
                    </div>
                  )}

                  {/* Action Revert Button */}
                  <div className="flex justify-end">
                    <button
                      onClick={() =>
                        onProposeRollback(
                          currentEvent.flag_name || '',
                          currentEvent.environment || 'production',
                          false,
                          `Revert change ${currentEvent.id} from Incident Replay`
                        )
                      }
                      className="px-3.5 py-1.5 bg-gradient-to-r from-cyan-600 to-teal-600 hover:from-cyan-500 hover:to-teal-500 text-white font-semibold rounded text-xs transition flex items-center space-x-1.5 shadow"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      <span>Revert via Action Service</span>
                    </button>
                  </div>
                </div>
              ) : (
                /* Policy Violation */
                <div className="space-y-3">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                    <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                      <span className="text-slate-500 block text-[10px] uppercase font-bold">
                        Violated Rule
                      </span>
                      <span className="font-mono text-amber-300 font-bold">
                        {currentEvent.rule_name || currentEvent.rule_id}
                      </span>
                    </div>
                    <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                      <span className="text-slate-500 block text-[10px] uppercase font-bold">
                        Severity & Auto-Revert
                      </span>
                      <span className="font-mono text-rose-400 font-bold uppercase">
                        {currentEvent.severity}{' '}
                        {currentEvent.auto_reverted ? '(Auto-Reverted)' : ''}
                      </span>
                    </div>
                    <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                      <span className="text-slate-500 block text-[10px] uppercase font-bold">
                        Flag Target
                      </span>
                      <span className="font-mono text-cyan-300 font-bold">
                        {currentEvent.flag_name}
                      </span>
                    </div>
                  </div>
                  <div className="p-3 bg-slate-950 rounded border border-slate-800 text-xs">
                    <span className="text-slate-500 block text-[10px] uppercase font-bold mb-1">
                      Policy Engine Enforcement Note
                    </span>
                    <p className="font-mono text-slate-300">{currentEvent.message}</p>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* TAB 2: ACTIVE INCIDENTS STREAM (ORIGINAL VIEW) */}
      {activeTab === 'stream' && (
        <div className="space-y-4">
          {incidents.length === 0 ? (
            <div className="p-8 bg-slate-900 rounded-xl border border-slate-800 text-center text-slate-400">
              <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
              <p className="font-semibold text-white">No Active Production Incidents</p>
              <p className="text-xs text-slate-400 mt-1">
                Open{' '}
                <a
                  href="http://127.0.0.1:8200/lab"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-cyan-400 underline"
                >
                  Scenario Lab
                </a>{' '}
                and run Scenario 5 (right after Scenario 1) to simulate a payment error surge and see suspect ranking.
              </p>
            </div>
          ) : (
            incidents.map((inc) => (
              <div
                key={inc.id}
                className="bg-slate-900 rounded-xl border-2 border-rose-900/60 p-5 shadow-2xl space-y-4"
              >
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                  <div className="flex items-center space-x-2">
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-rose-950 text-rose-300 border border-rose-800">
                      {inc.severity} INCIDENT
                    </span>
                    <span className="font-bold text-white text-base">{inc.title}</span>
                  </div>

                  <div className="flex items-center space-x-2 text-xs text-slate-400">
                    <Clock className="w-3.5 h-3.5" />
                    <span>Started: {new Date(inc.started_at).toLocaleString()}</span>
                  </div>
                </div>

                {/* Endpoint & Error Count Summary */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                    <span className="text-slate-500 block text-[10px] uppercase">
                      Affected Endpoint
                    </span>
                    <span className="font-mono text-cyan-300 font-bold">
                      {inc.affected_endpoint}
                    </span>
                  </div>
                  <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                    <span className="text-slate-500 block text-[10px] uppercase">
                      Error Surge Volume
                    </span>
                    <span className="font-mono text-rose-400 font-bold">
                      {inc.error_count} errors logged
                    </span>
                  </div>
                </div>

                {/* Suspect Flags Ranking */}
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold text-slate-400 uppercase tracking-wider flex items-center space-x-1.5">
                    <Activity className="w-3.5 h-3.5 text-amber-400" />
                    <span>Correlated Suspect Flags (Temporal Proximity + AST Callgraph)</span>
                  </h3>

                  <div className="space-y-2">
                    {inc.suspect_flags?.map((suspect, idx) => (
                      <div
                        key={idx}
                        className="p-3 bg-slate-950 rounded-lg border border-slate-800 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 text-xs"
                      >
                        <div>
                          <div className="flex items-center space-x-2">
                            <span className="font-mono font-bold text-white text-sm">
                              {suspect.flag_name}
                            </span>
                            <span className="px-1.5 py-0.5 rounded bg-amber-950 text-amber-300 text-[10px] font-bold border border-amber-800">
                              Confidence: {Math.round(suspect.score * 100)}%
                            </span>
                          </div>
                          <p className="text-slate-400 text-[11px] mt-1">{suspect.reason}</p>
                          <div className="mt-1 font-mono text-[10px] text-slate-500">
                            {suspect.file && suspect.line ? (
                              <span>
                                AST Code Ref: {suspect.file}:{suspect.line} ({suspect.function})
                              </span>
                            ) : (
                              <span className="text-slate-600 italic">no code match</span>
                            )}
                          </div>
                        </div>

                        {/* Rollback Proposal Button */}
                        <button
                          onClick={() =>
                            onProposeRollback(
                              suspect.flag_name,
                              'production',
                              false,
                              `Emergency incident rollback for ${inc.id}`
                            )
                          }
                          className="self-start sm:self-center px-3 py-1.5 bg-gradient-to-r from-rose-600 to-amber-600 hover:from-rose-500 hover:to-amber-500 text-white font-semibold rounded text-xs transition flex items-center space-x-1.5 shadow"
                        >
                          <RotateCcw className="w-3.5 h-3.5" />
                          <span>Propose Rollback in Action Service</span>
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  )
}

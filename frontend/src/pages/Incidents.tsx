import React, { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { Incident } from '../types'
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
} from 'lucide-react'

interface IncidentsProps {
  onProposeRollback: (flagName: string, env: string, targetEnabled: boolean, reason: string) => void
}

export const Incidents: React.FC<IncidentsProps> = ({ onProposeRollback }) => {
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [loading, setLoading] = useState(true)

  const loadIncidents = async () => {
    setLoading(true)
    try {
      const res = await api.getIncidents()
      setIncidents(res.incidents || [])
    } catch (err: any) {
      console.error('Failed to load incidents:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadIncidents()
  }, [])

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <Flame className="w-6 h-6 text-rose-500" />
            <span>Incident Correlation & Root Cause Analysis</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Correlates production error spikes with feature flag changes using temporal proximity and AST callgraph weights.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="incidents" />
          <button
            onClick={loadIncidents}
            className="self-start md:self-auto px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Refresh Incidents</span>
          </button>
        </div>
      </div>

      {/* Incident Cards Stream */}
      <div className="space-y-4">
        {incidents.length === 0 ? (
          <div className="p-8 bg-slate-900 rounded-xl border border-slate-800 text-center text-slate-400">
            <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
            <p className="font-semibold text-white">No Active Production Incidents</p>
            <p className="text-xs text-slate-400 mt-1">
              Open <a href="http://127.0.0.1:8200/lab" target="_blank" rel="noopener noreferrer" className="text-cyan-400 underline">Scenario Lab</a> and run Scenario 5 (right after Scenario 1) to simulate a payment error surge and see suspect ranking.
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
                  <span className="text-slate-500 block text-[10px] uppercase">Affected Endpoint</span>
                  <span className="font-mono text-cyan-300 font-bold">{inc.affected_endpoint}</span>
                </div>
                <div className="p-2.5 bg-slate-950 rounded border border-slate-800">
                  <span className="text-slate-500 block text-[10px] uppercase">Error Surge Volume</span>
                  <span className="font-mono text-rose-400 font-bold">{inc.error_count} errors logged</span>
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
                            <span>AST Code Ref: {suspect.file}:{suspect.line} ({suspect.function})</span>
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
    </div>
  )
}

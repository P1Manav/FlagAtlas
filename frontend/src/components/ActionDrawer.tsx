import React, { useState, useEffect, useCallback } from 'react'
import { api } from '../api/client'
import type { ActionPreviewRequest, ActionPreviewResponse } from '../types'
import { GlassPanel, MonoLabel } from '../ui'
import {
  X,
  AlertTriangle,
  CheckCircle2,
  ArrowRight,
  RotateCcw,
  Key,
  Layers,
  Terminal,
  Compass,
} from 'lucide-react'

interface ActionDrawerProps {
  isOpen: boolean
  onClose: () => void
  initialRequest?: ActionPreviewRequest | null
  onSuccess?: () => void
}

type Step = 'preview' | 'approved' | 'applied' | 'error'

export const ActionDrawer: React.FC<ActionDrawerProps> = ({
  isOpen,
  onClose,
  initialRequest,
  onSuccess,
}) => {
  const [step, setStep] = useState<Step>('preview')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Request form state
  const [flagName, setFlagName] = useState('')
  const [environment, setEnvironment] = useState('development')
  const [enabled, setEnabled] = useState(false)
  const [reason, setReason] = useState('')

  // Preview data
  const [previewData, setPreviewData] = useState<ActionPreviewResponse | null>(null)
  const [applyResult, setApplyResult] = useState<{
    status: string
    verified: boolean
    ledger_seq: number
    undo_token?: string
    message: string
  } | null>(null)

  const runPreviewRequest = useCallback(async (payload: ActionPreviewRequest) => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.previewAction(payload)
      setPreviewData(res)
      setStep('preview')
    } catch (err: any) {
      setError(err.message || 'Failed to generate preview')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    if (isOpen) {
      window.addEventListener('keydown', handleKeyDown)
      return () => window.removeEventListener('keydown', handleKeyDown)
    }
  }, [isOpen, onClose])

  useEffect(() => {
    if (initialRequest) {
      setFlagName(initialRequest.flag_name)
      setEnvironment(initialRequest.environment)
      setEnabled(initialRequest.target_state.enabled)
      setReason(initialRequest.reason || 'Manual change via FlagAtlas control plane')
      runPreviewRequest(initialRequest)
    } else {
      setPreviewData(null)
      setApplyResult(null)
      setStep('preview')
      setError(null)
    }
  }, [initialRequest, isOpen, runPreviewRequest])

  const handleGeneratePreview = async (req?: ActionPreviewRequest) => {
    const payload: ActionPreviewRequest = req || {
      flag_name: flagName,
      environment,
      target_state: { enabled },
      reason: reason || 'Manual change via FlagAtlas control plane',
    }
    await runPreviewRequest(payload)
  }

  const handleApprove = async () => {
    if (!previewData) return
    setLoading(true)
    setError(null)
    try {
      await api.approveAction(previewData.token, previewData.diff_hash)
      setStep('approved')
    } catch (err: any) {
      setError(err.message || 'Approval failed')
    } finally {
      setLoading(false)
    }
  }

  const handleApply = async () => {
    if (!previewData) return
    setLoading(true)
    setError(null)
    try {
      const res = await api.applyAction(previewData.token, previewData.diff_hash)
      setApplyResult(res)
      setStep('applied')
      if (onSuccess) onSuccess()
    } catch (err: any) {
      setError(err.message || 'Apply operation failed')
    } finally {
      setLoading(false)
    }
  }

  const handleUndo = async () => {
    if (!applyResult?.undo_token) return
    setLoading(true)
    setError(null)
    try {
      await api.undoAction(applyResult.undo_token)
      alert('Action successfully reverted in Flagsmith with drift check and recorded in ledger.')
      onClose()
      if (onSuccess) onSuccess()
    } catch (err: any) {
      setError(err.message || 'Undo operation failed')
    } finally {
      setLoading(false)
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 overflow-hidden bg-black/75 backdrop-blur-md flex justify-end animate-fade-in">
      <div className="w-full max-w-xl bg-[#1F044D]/95 backdrop-blur-xl border-l border-white/10 text-[#EAF0FF] p-6 flex flex-col h-full shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-white/10">
          <div className="flex items-center space-x-2.5">
            <div className="w-9 h-9 rounded-xl bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center">
              <Compass className="w-5 h-5 text-cyan-400" />
            </div>
            <div>
              <MonoLabel text="MUTATION GATEWAY" coordinate="SVC-001 / FLAGS-OUT" accent />
              <h2 className="text-lg font-serif font-bold text-[#EAF0FF] tracking-tight">
                Flagsmith Action Service
              </h2>
            </div>
          </div>
          <button
            id="btn-close-action-drawer"
            aria-label="Close Action Drawer"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/5 border border-transparent hover:border-white/10 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Progress Stepper */}
        <div className="flex items-center justify-between my-4 px-3 py-2.5 bg-[#130031]/90 rounded-xl border border-white/8 text-xs font-mono">
          <div
            className={`flex items-center space-x-1.5 ${
              step === 'preview' ? 'text-cyan-400 font-bold' : 'text-slate-400'
            }`}
          >
            <span className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] ${step === 'preview' ? 'bg-cyan-500/20 border border-cyan-500/40 text-cyan-300' : 'bg-white/5 border border-white/10 text-slate-400'}`}>1</span>
            <span>Preview Diff</span>
          </div>
          <ArrowRight className="w-3.5 h-3.5 text-slate-600" />
          <div
            className={`flex items-center space-x-1.5 ${
              step === 'approved' ? 'text-[#E8B04B] font-bold' : 'text-slate-400'
            }`}
          >
            <span className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] ${step === 'approved' ? 'bg-[#E8B04B]/20 border border-[#E8B04B]/40 text-[#E8B04B]' : 'bg-white/5 border border-white/10 text-slate-400'}`}>2</span>
            <span>Approve Hash</span>
          </div>
          <ArrowRight className="w-3.5 h-3.5 text-slate-600" />
          <div
            className={`flex items-center space-x-1.5 ${
              step === 'applied' ? 'text-emerald-400 font-bold' : 'text-slate-400'
            }`}
          >
            <span className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] ${step === 'applied' ? 'bg-emerald-500/20 border border-emerald-500/40 text-emerald-300' : 'bg-white/5 border border-white/10 text-slate-400'}`}>3</span>
            <span>Apply & Verify</span>
          </div>
        </div>

        {/* Error message */}
        {error && (
          <div className="mb-4 p-3 bg-rose-950/60 border border-rose-800/80 rounded-xl text-rose-200 text-xs flex items-start space-x-2.5">
            <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Action Failed</p>
              <p className="text-rose-300 mt-0.5">{error}</p>
            </div>
          </div>
        )}

        {/* Content Body */}
        <div className="flex-1 overflow-y-auto space-y-4 pr-1">
          {!previewData ? (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-mono font-medium text-slate-400 mb-1.5 uppercase">
                  Target Flag Name
                </label>
                <input
                  type="text"
                  value={flagName}
                  onChange={(e) => setFlagName(e.target.value)}
                  placeholder="e.g. payment_auth_required"
                  className="w-full px-3 py-2 bg-[#130031] border border-white/10 rounded-xl text-sm font-mono text-white focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-mono font-medium text-slate-400 mb-1.5 uppercase">
                    Target Environment
                  </label>
                  <select
                    value={environment}
                    onChange={(e) => setEnvironment(e.target.value)}
                    className="w-full px-3 py-2 bg-[#130031] border border-white/10 rounded-xl text-sm font-mono text-white focus:outline-none focus:border-cyan-500"
                  >
                    <option value="development">development</option>
                    <option value="staging">staging</option>
                    <option value="production">production</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-mono font-medium text-slate-400 mb-1.5 uppercase">
                    Target Enabled State
                  </label>
                  <div className="flex items-center h-10 space-x-3">
                    <button
                      type="button"
                      onClick={() => setEnabled(!enabled)}
                      className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                        enabled ? 'bg-cyan-600' : 'bg-slate-800 border border-white/10'
                      }`}
                    >
                      <span
                        className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                          enabled ? 'translate-x-6' : 'translate-x-1'
                        }`}
                      />
                    </button>
                    <span className="text-xs font-mono font-semibold uppercase tracking-wider text-slate-300">
                      {enabled ? 'ENABLED' : 'DISABLED'}
                    </span>
                  </div>
                </div>
              </div>

              <div>
                <label className="block text-xs font-mono font-medium text-slate-400 mb-1.5 uppercase">
                  Audit Reason (Ledger Requirement)
                </label>
                <textarea
                  rows={2}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Required audit reason for hash-chained ledger..."
                  className="w-full px-3 py-2 bg-[#130031] border border-white/10 rounded-xl text-sm font-sans text-white focus:outline-none focus:border-cyan-500"
                />
              </div>

              <button
                onClick={() => handleGeneratePreview()}
                disabled={loading || !flagName}
                className="w-full py-2.5 bg-gradient-to-r from-cyan-600 to-blue-600 hover:from-cyan-500 hover:to-blue-500 disabled:opacity-50 text-white font-medium rounded-xl text-xs font-mono uppercase tracking-wider transition flex items-center justify-center space-x-2 shadow-lg shadow-cyan-900/20"
              >
                <Terminal className="w-4 h-4" />
                <span>{loading ? 'Analyzing Diff...' : 'Generate Action Preview'}</span>
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              {/* Diff summary box */}
              <GlassPanel className="p-4 border-white/10 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono font-semibold text-slate-400 uppercase tracking-wider">
                    Target Flag
                  </span>
                  <span className="text-xs font-mono font-bold text-cyan-400 px-2.5 py-0.5 bg-cyan-950/60 rounded-lg border border-cyan-800/80">
                    {previewData.flag_name} ({previewData.environment})
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-3 text-xs font-mono">
                  <div className="p-2.5 bg-[#130031] rounded-lg border border-white/5">
                    <span className="text-slate-500 block mb-1 text-[10px] uppercase">Current State</span>
                    <span
                      className={`font-semibold ${
                        previewData.current_state?.enabled ? 'text-emerald-400' : 'text-slate-400'
                      }`}
                    >
                      {previewData.current_state?.enabled ? 'ENABLED' : 'DISABLED'}
                    </span>
                  </div>
                  <div className="p-2.5 bg-[#130031] rounded-lg border border-white/5">
                    <span className="text-slate-500 block mb-1 text-[10px] uppercase">Target State</span>
                    <span
                      className={`font-semibold ${
                        previewData.target_state?.enabled ? 'text-emerald-400' : 'text-slate-400'
                      }`}
                    >
                      {previewData.target_state?.enabled ? 'ENABLED' : 'DISABLED'}
                    </span>
                  </div>
                </div>

                {/* Diff Hash Display */}
                <div>
                  <div className="flex items-center justify-between text-xs text-slate-400 mb-1">
                    <span className="flex items-center space-x-1 font-mono text-[11px]">
                      <Key className="w-3.5 h-3.5 text-[#E8B04B]" />
                      <span>Cryptographic Diff Hash</span>
                    </span>
                    <span className="text-[10px] font-mono text-[#E8B04B]/70">SHA-256 bound</span>
                  </div>
                  <div className="p-2.5 bg-[#130031] rounded-lg border border-amber-500/20 font-mono text-[11px] text-[#E8B04B] break-all select-all">
                    {previewData.diff_hash}
                  </div>
                </div>

                {/* Migration Check Box */}
                <div
                  className={`p-3 rounded-xl border text-xs ${
                    previewData.migration_check?.status === 'pass'
                      ? 'bg-emerald-950/40 border-emerald-800/60 text-emerald-300'
                      : previewData.migration_check?.status === 'block'
                      ? 'bg-rose-950/50 border-rose-800/60 text-rose-300'
                      : 'bg-amber-950/40 border-amber-800/60 text-amber-300'
                  }`}
                >
                  <div className="flex items-center space-x-1.5 font-semibold font-mono mb-1">
                    <Layers className="w-3.5 h-3.5" />
                    <span>Database Migration Gatekeeper: {previewData.migration_check?.status.toUpperCase()}</span>
                  </div>
                  <p className="text-[11px] opacity-90 font-sans">{previewData.migration_check?.message}</p>
                </div>
              </GlassPanel>

              {/* Step: Applied View */}
              {step === 'applied' && applyResult && (
                <div className="p-4 bg-emerald-950/40 border border-emerald-800/60 rounded-xl text-emerald-200 space-y-2.5">
                  <div className="flex items-center space-x-2 font-semibold text-sm">
                    <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                    <span>Applied & Cryptographically Verified</span>
                  </div>
                  <p className="text-xs text-emerald-300">
                    Live Flagsmith state verified against target specification. Written to immutable SQLite hash-chained ledger.
                  </p>
                  <div className="text-xs font-mono bg-[#130031] p-2.5 rounded-lg border border-emerald-900/50 flex items-center justify-between">
                    <span>Ledger Sequence:</span>
                    <span className="font-bold text-white">#{applyResult.ledger_seq}</span>
                  </div>
                  {applyResult.undo_token && (
                    <button
                      onClick={handleUndo}
                      disabled={loading}
                      className="mt-2 w-full py-2 bg-white/5 hover:bg-white/10 text-[#E8B04B] text-xs font-mono font-semibold rounded-lg border border-[#E8B04B]/40 flex items-center justify-center space-x-1.5 transition"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      <span>Undo This Change (Safe Drift Check)</span>
                    </button>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Footer Actions */}
        {previewData && (
          <div className="pt-4 border-t border-white/10 flex items-center justify-between space-x-3">
            <button
              onClick={() => {
                setPreviewData(null)
                setStep('preview')
              }}
              className="px-3 py-2 text-xs font-mono text-slate-400 hover:text-slate-200 transition"
            >
              Reset
            </button>

            <div className="flex items-center space-x-2">
              {step === 'preview' && (
                <button
                  onClick={handleApprove}
                  disabled={loading || previewData.migration_check?.status === 'block'}
                  className="px-4 py-2 bg-[#E8B04B] hover:bg-[#d49e3d] disabled:opacity-50 text-black font-mono font-bold rounded-xl text-xs transition flex items-center space-x-1.5 shadow-md shadow-[#E8B04B]/20"
                >
                  <Key className="w-3.5 h-3.5" />
                  <span>{loading ? 'Approving...' : 'Approve Diff Hash'}</span>
                </button>
              )}

              {step === 'approved' && (
                <button
                  onClick={handleApply}
                  disabled={loading}
                  className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-mono font-bold rounded-xl text-xs transition flex items-center space-x-1.5 shadow-md shadow-emerald-900/30"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>{loading ? 'Applying to Flagsmith...' : 'Apply & Verify Live'}</span>
                </button>
              )}

              {step === 'applied' && (
                <button
                  onClick={onClose}
                  className="px-4 py-2 bg-white/10 hover:bg-white/20 text-white font-mono rounded-xl text-xs transition"
                >
                  Close
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

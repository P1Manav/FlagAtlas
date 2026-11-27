import React, { useState, useEffect } from 'react'
import { api } from '../api/client'
import type { ActionPreviewRequest, ActionPreviewResponse } from '../types'
import {
  X,
  AlertTriangle,
  CheckCircle2,
  ShieldAlert,
  ArrowRight,
  RotateCcw,
  Key,
  Layers,
  Terminal,
  Clock,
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

  useEffect(() => {
    if (initialRequest) {
      setFlagName(initialRequest.flag_name)
      setEnvironment(initialRequest.environment)
      setEnabled(initialRequest.target_state.enabled)
      setReason(initialRequest.reason || 'Manual change via FlagAtlas control plane')
      handleGeneratePreview(initialRequest)
    } else {
      setPreviewData(null)
      setApplyResult(null)
      setStep('preview')
      setError(null)
    }
  }, [initialRequest, isOpen])

  const handleGeneratePreview = async (req?: ActionPreviewRequest) => {
    setLoading(true)
    setError(null)
    try {
      const payload: ActionPreviewRequest = req || {
        flag_name: flagName,
        environment,
        target_state: { enabled },
        reason: reason || 'Manual change via FlagAtlas control plane',
      }
      const res = await api.previewAction(payload)
      setPreviewData(res)
      setStep('preview')
    } catch (err: any) {
      setError(err.message || 'Failed to generate preview')
    } finally {
      setLoading(false)
    }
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
    <div className="fixed inset-0 z-50 overflow-hidden bg-black/60 backdrop-blur-sm flex justify-end">
      <div className="w-full max-w-xl bg-slate-900 border-l border-slate-800 text-slate-100 p-6 flex flex-col h-full shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-800">
          <div className="flex items-center space-x-2">
            <ShieldAlert className="w-6 h-6 text-cyan-400" />
            <h2 className="text-xl font-bold tracking-tight">Flagsmith Action Service</h2>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-md text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Progress Stepper */}
        <div className="flex items-center justify-between my-4 px-2 py-2.5 bg-slate-950 rounded-lg border border-slate-800 text-xs">
          <div
            className={`flex items-center space-x-1.5 ${
              step === 'preview' ? 'text-cyan-400 font-bold' : 'text-slate-400'
            }`}
          >
            <span className="w-5 h-5 rounded-full bg-slate-800 flex items-center justify-center">1</span>
            <span>Preview Diff</span>
          </div>
          <ArrowRight className="w-3.5 h-3.5 text-slate-600" />
          <div
            className={`flex items-center space-x-1.5 ${
              step === 'approved' ? 'text-amber-400 font-bold' : 'text-slate-400'
            }`}
          >
            <span className="w-5 h-5 rounded-full bg-slate-800 flex items-center justify-center">2</span>
            <span>Approve Hash</span>
          </div>
          <ArrowRight className="w-3.5 h-3.5 text-slate-600" />
          <div
            className={`flex items-center space-x-1.5 ${
              step === 'applied' ? 'text-emerald-400 font-bold' : 'text-slate-400'
            }`}
          >
            <span className="w-5 h-5 rounded-full bg-slate-800 flex items-center justify-center">3</span>
            <span>Apply & Verify</span>
          </div>
        </div>

        {/* Error message */}
        {error && (
          <div className="mb-4 p-3 bg-rose-950/80 border border-rose-800 rounded-lg text-rose-200 text-xs flex items-start space-x-2">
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
                <label className="block text-xs font-medium text-slate-400 mb-1">Feature Flag Name</label>
                <input
                  type="text"
                  value={flagName}
                  onChange={(e) => setFlagName(e.target.value)}
                  placeholder="e.g. payment_auth_required"
                  className="w-full px-3 py-2 bg-slate-950 border border-slate-700 rounded-md text-sm text-slate-100 focus:outline-none focus:border-cyan-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-400 mb-1">Environment</label>
                  <select
                    value={environment}
                    onChange={(e) => setEnvironment(e.target.value)}
                    className="w-full px-3 py-2 bg-slate-950 border border-slate-700 rounded-md text-sm text-slate-100 focus:outline-none focus:border-cyan-500"
                  >
                    <option value="development">development</option>
                    <option value="staging">staging</option>
                    <option value="production">production</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-400 mb-1">Target Enabled State</label>
                  <div className="flex items-center h-10 space-x-3">
                    <button
                      type="button"
                      onClick={() => setEnabled(!enabled)}
                      className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                        enabled ? 'bg-cyan-600' : 'bg-slate-700'
                      }`}
                    >
                      <span
                        className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                          enabled ? 'translate-x-6' : 'translate-x-1'
                        }`}
                      />
                    </button>
                    <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                      {enabled ? 'ENABLED' : 'DISABLED'}
                    </span>
                  </div>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-400 mb-1">Audit Reason</label>
                <textarea
                  rows={2}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Required audit reason for hash-chained ledger..."
                  className="w-full px-3 py-2 bg-slate-950 border border-slate-700 rounded-md text-sm text-slate-100 focus:outline-none focus:border-cyan-500"
                />
              </div>

              <button
                onClick={() => handleGeneratePreview()}
                disabled={loading || !flagName}
                className="w-full py-2.5 bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white font-medium rounded-md text-sm transition flex items-center justify-center space-x-2"
              >
                <Terminal className="w-4 h-4" />
                <span>{loading ? 'Analyzing Diff...' : 'Generate Action Preview'}</span>
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              {/* Diff summary box */}
              <div className="p-4 bg-slate-950 rounded-lg border border-slate-800 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
                    Target Flag
                  </span>
                  <span className="text-xs font-mono font-bold text-cyan-400 px-2 py-0.5 bg-cyan-950/60 rounded border border-cyan-800">
                    {previewData.flag_name} ({previewData.environment})
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="p-2 bg-slate-900 rounded border border-slate-800">
                    <span className="text-slate-500 block mb-1">Current State</span>
                    <span
                      className={`font-semibold ${
                        previewData.current_state?.enabled ? 'text-emerald-400' : 'text-slate-400'
                      }`}
                    >
                      {previewData.current_state?.enabled ? 'ENABLED' : 'DISABLED'}
                    </span>
                  </div>
                  <div className="p-2 bg-slate-900 rounded border border-slate-800">
                    <span className="text-slate-500 block mb-1">Target State</span>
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
                    <span className="flex items-center space-x-1">
                      <Key className="w-3.5 h-3.5 text-amber-400" />
                      <span>Cryptographic Diff Hash</span>
                    </span>
                    <span className="text-[10px] text-slate-500">SHA-256 bound</span>
                  </div>
                  <div className="p-2 bg-slate-900/90 rounded border border-slate-800 font-mono text-[11px] text-amber-300 break-all select-all">
                    {previewData.diff_hash}
                  </div>
                </div>

                {/* Migration Check Box */}
                <div
                  className={`p-3 rounded border text-xs ${
                    previewData.migration_check?.status === 'pass'
                      ? 'bg-emerald-950/40 border-emerald-800 text-emerald-300'
                      : previewData.migration_check?.status === 'block'
                      ? 'bg-rose-950/50 border-rose-800 text-rose-300'
                      : 'bg-amber-950/40 border-amber-800 text-amber-300'
                  }`}
                >
                  <div className="flex items-center space-x-1.5 font-semibold mb-1">
                    <Layers className="w-3.5 h-3.5" />
                    <span>Database Migration Gatekeeper: {previewData.migration_check?.status.toUpperCase()}</span>
                  </div>
                  <p className="text-[11px] opacity-90">{previewData.migration_check?.message}</p>
                </div>
              </div>

              {/* Step: Applied View */}
              {step === 'applied' && applyResult && (
                <div className="p-4 bg-emerald-950/50 border border-emerald-800 rounded-lg text-emerald-200 space-y-2">
                  <div className="flex items-center space-x-2 font-semibold text-sm">
                    <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                    <span>Applied & Cryptographically Verified</span>
                  </div>
                  <p className="text-xs text-emerald-300">
                    Live Flagsmith state verified against target specification. Written to immutable SQLite hash-chained ledger.
                  </p>
                  <div className="text-xs font-mono bg-slate-950/80 p-2 rounded border border-emerald-900/50">
                    Ledger Sequence: #{applyResult.ledger_seq}
                  </div>
                  {applyResult.undo_token && (
                    <button
                      onClick={handleUndo}
                      disabled={loading}
                      className="mt-2 w-full py-2 bg-slate-800 hover:bg-slate-700 text-amber-300 text-xs font-semibold rounded border border-amber-600/40 flex items-center justify-center space-x-1.5 transition"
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
          <div className="pt-4 border-t border-slate-800 flex items-center justify-between space-x-3">
            <button
              onClick={() => {
                setPreviewData(null)
                setStep('preview')
              }}
              className="px-3 py-2 text-xs text-slate-400 hover:text-slate-200 transition"
            >
              Reset
            </button>

            <div className="flex items-center space-x-2">
              {step === 'preview' && (
                <button
                  onClick={handleApprove}
                  disabled={loading || previewData.migration_check?.status === 'block'}
                  className="px-4 py-2 bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white font-medium rounded-md text-xs transition flex items-center space-x-1.5"
                >
                  <Key className="w-3.5 h-3.5" />
                  <span>{loading ? 'Approving...' : 'Approve Diff Hash'}</span>
                </button>
              )}

              {step === 'approved' && (
                <button
                  onClick={handleApply}
                  disabled={loading}
                  className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-medium rounded-md text-xs transition flex items-center space-x-1.5"
                >
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>{loading ? 'Applying to Flagsmith...' : 'Apply & Verify Live'}</span>
                </button>
              )}

              {step === 'applied' && (
                <button
                  onClick={onClose}
                  className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white font-medium rounded-md text-xs transition"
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

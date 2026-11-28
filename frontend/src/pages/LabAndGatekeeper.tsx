import React, { useState } from 'react'
import { api } from '../api/client'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { GlassPanel, MonoLabel } from '../ui'
import {
  FlaskConical,
  Layers,
  ArrowRight,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  Play,
  RotateCcw,
  Sliders,
  ExternalLink,
} from 'lucide-react'

export const LabAndGatekeeper: React.FC = () => {
  // Sandbox State
  const [scenario, setScenario] = useState('payment_bypass_probe')
  const [sandboxResult, setSandboxResult] = useState<any>(null)
  const [sandboxLoading, setSandboxLoading] = useState(false)

  // Migration Check State
  const [gateResult, setGateResult] = useState<any>(null)
  const [gateLoading, setGateLoading] = useState(false)

  // Postman Diff State
  const [diffFlag, setDiffFlag] = useState('payment_auth_required')
  const [diffResult, setDiffResult] = useState<any>(null)
  const [diffLoading, setDiffLoading] = useState(false)

  // Staging Toggle State
  const [toggleFlag, setToggleFlag] = useState('new_checkout_flow')
  const [toggleResult, setToggleResult] = useState<any>(null)
  const [toggleLoading, setToggleLoading] = useState(false)

  const handleRunSandbox = async () => {
    setSandboxLoading(true)
    try {
      const res = await api.runSandbox({ scenario })
      setSandboxResult(res)
    } catch (err: any) {
      alert(`Sandbox run failed: ${err.message}`)
    } finally {
      setSandboxLoading(false)
    }
  }

  const handleCheckMigration = async () => {
    setGateLoading(true)
    try {
      const res = await api.checkMigrationGate()
      setGateResult(res)
    } catch (err: any) {
      alert(`Migration check failed: ${err.message}`)
    } finally {
      setGateLoading(false)
    }
  }

  const handleCheckDiff = async () => {
    setDiffLoading(true)
    try {
      const res = await api.getPostmanDiff(diffFlag)
      setDiffResult(res)
    } catch (err: any) {
      alert(`Postman diff failed: ${err.message}`)
    } finally {
      setDiffLoading(false)
    }
  }

  const handleStagingToggle = async () => {
    setToggleLoading(true)
    try {
      const res = await api.toggleStagingPreview(toggleFlag)
      setToggleResult(res)
    } catch (err: any) {
      alert(`Staging toggle failed: ${err.message}`)
    } finally {
      setToggleLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="EXPERIMENTAL LAB & INTEGRITY" coordinate="LAB-005 / GATEKEEPER" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#EAF0FF] flex items-center space-x-2.5 mt-1">
            <FlaskConical className="w-7 h-7 text-cyan-400" />
            <span>Security Sandbox Lab & Migration Gatekeeper</span>
          </h1>
          <p className="text-sm text-slate-400 font-sans mt-1">
            Specialized diagnostic utilities: intentional misuse simulations, database migration safety gates, and Postman drift verification.
          </p>
        </div>
        <PageHelpButton tabId="lab" />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Section 1: Migration Gatekeeper */}
        <GlassPanel className="p-5 space-y-4">
          <div className="flex items-center space-x-2 pb-2 border-b border-white/8">
            <Layers className="w-5 h-5 text-indigo-400" />
            <h2 className="text-base font-serif font-bold text-white">Database Migration Gatekeeper</h2>
          </div>
          <p className="text-xs text-slate-300 font-sans">
            Verifies that database schema migrations in demo-shop SQLite DB have executed before corresponding gated flags can be enabled.
          </p>

          <button
            onClick={handleCheckMigration}
            disabled={gateLoading}
            className="w-full py-2.5 bg-gradient-to-r from-indigo-600 to-blue-600 hover:from-indigo-500 hover:to-blue-500 disabled:opacity-50 text-white font-mono font-semibold text-xs rounded-xl transition flex items-center justify-center space-x-2 shadow-lg shadow-indigo-900/20"
          >
            <ShieldCheck className="w-4 h-4" />
            <span>{gateLoading ? 'Auditing SQLite Schema...' : 'Run Migration Gate Audit'}</span>
          </button>

          {gateResult && (
            <div
              className={`p-3 rounded-xl border text-xs font-mono ${
                gateResult.status === 'pass'
                  ? 'bg-emerald-950/40 border-emerald-800/60 text-emerald-200'
                  : 'bg-rose-950/50 border-rose-800/60 text-rose-200'
              }`}
            >
              <div className="font-bold uppercase tracking-wider mb-1">
                Verdict: {gateResult.status}
              </div>
              <p className="text-[11px] opacity-90 font-sans">{gateResult.message}</p>
              {gateResult.unapplied_migrations?.length > 0 && (
                <div className="mt-2 text-rose-300 font-mono text-[10px]">
                  Unapplied: {gateResult.unapplied_migrations.join(', ')}
                </div>
              )}
            </div>
          )}
        </GlassPanel>

        {/* Section 2: Sandbox Misuse Simulator */}
        <GlassPanel className="p-5 space-y-4">
          <div className="flex items-center space-x-2 pb-2 border-b border-white/8">
            <FlaskConical className="w-5 h-5 text-cyan-400" />
            <h2 className="text-base font-serif font-bold text-white">Sandbox Misuse Simulator</h2>
          </div>
          <p className="text-xs text-slate-300 font-sans">
            Dispatches automated probes against running demo-shop to simulate flag tampering and verify guard enforcement.
          </p>

          <div className="flex space-x-2">
            <select
              value={scenario}
              onChange={(e) => setScenario(e.target.value)}
              className="flex-1 px-3 py-1.5 bg-[#06080F] border border-white/10 rounded-xl text-xs text-slate-100 font-mono focus:outline-none focus:border-cyan-500"
            >
              <option value="payment_bypass_probe">Probe: Bypass Payment Guard</option>
              <option value="admin_api_probe">Probe: Unauthenticated Admin Stats</option>
              <option value="debug_leak_probe">Probe: Verbose Error Leaks</option>
            </select>
            <button
              onClick={handleRunSandbox}
              disabled={sandboxLoading}
              className="px-4 py-1.5 bg-gradient-to-r from-cyan-600 to-blue-600 hover:from-cyan-500 hover:to-blue-500 disabled:opacity-50 text-white font-mono font-semibold text-xs rounded-xl transition flex items-center space-x-1 shadow-md shadow-cyan-900/20"
            >
              <Play className="w-3.5 h-3.5" />
              <span>Probe</span>
            </button>
          </div>

          {sandboxResult && (
            <div className="p-3 bg-[#06080F] rounded-xl border border-white/8 text-xs font-mono space-y-2">
              <div className="flex items-center justify-between text-slate-400">
                <span>Status: <strong className="text-white">{sandboxResult.status}</strong></span>
                {sandboxResult.probes_count !== undefined && (
                  <span className="text-cyan-400 font-bold">{sandboxResult.probes_count} Probes Executed</span>
                )}
              </div>
              {sandboxResult.probes && sandboxResult.probes.length > 0 && (
                <div className="space-y-1 pt-1 border-t border-white/8">
                  <span className="text-[10px] text-slate-400 uppercase font-bold block">
                    Generated Scanner Probes:
                  </span>
                  {sandboxResult.probes.map((p: any, i: number) => (
                    <div
                      key={i}
                      className="p-1.5 bg-[#0B1020] rounded-lg border border-white/5 flex items-center justify-between text-[11px]"
                    >
                      <span className="text-slate-200">
                        <strong className="text-cyan-400 mr-1">{p.method}</strong>
                        {p.path} ({p.category})
                      </span>
                      <span
                        className={`font-bold ${
                          p.status_code === 200 ? 'text-rose-400' : 'text-emerald-400'
                        }`}
                      >
                        HTTP {p.status_code}
                      </span>
                    </div>
                  ))}
                </div>
              )}
              <pre className="text-[11px] text-cyan-300 overflow-x-auto max-h-48 pt-1 border-t border-white/8">
                {JSON.stringify(sandboxResult, null, 2)}
              </pre>
            </div>
          )}
        </GlassPanel>

        {/* Section 3: Flag Postman Drift View */}
        <GlassPanel className="p-5 space-y-4">
          <div className="flex items-center space-x-2 pb-2 border-b border-white/8">
            <Sliders className="w-5 h-5 text-[#E8B04B]" />
            <h2 className="text-base font-serif font-bold text-white">Flag Postman Drift Verifier</h2>
          </div>
          <p className="text-xs text-slate-300 font-sans">
            Compares live Flagsmith API response with FlagAtlas snapshot to detect unapproved dashboard edits.
          </p>

          <div className="flex space-x-2">
            <input
              type="text"
              value={diffFlag}
              onChange={(e) => setDiffFlag(e.target.value)}
              placeholder="e.g. payment_auth_required"
              className="flex-1 px-3 py-1.5 bg-[#06080F] border border-white/10 rounded-xl text-xs text-slate-100 font-mono focus:outline-none focus:border-[#E8B04B]"
            />
            <button
              onClick={handleCheckDiff}
              disabled={diffLoading}
              className="px-4 py-1.5 bg-[#E8B04B] hover:bg-[#d49e3d] disabled:opacity-50 text-black font-mono font-bold text-xs rounded-xl transition shadow-md shadow-[#E8B04B]/20"
            >
              Check Diff
            </button>
          </div>

          {diffResult && (
            <div className="p-3 bg-[#06080F] rounded-xl border border-white/8 text-xs font-mono">
              <pre className="text-[11px] text-[#E8B04B] overflow-x-auto">
                {JSON.stringify(diffResult, null, 2)}
              </pre>
            </div>
          )}
        </GlassPanel>

        {/* Section 4: Component Preview & Staging Live Toggle */}
        <GlassPanel className="p-5 space-y-4 col-span-1 md:col-span-2">
          <div className="flex items-center justify-between pb-2 border-b border-white/8">
            <div className="flex items-center space-x-2">
              <ExternalLink className="w-5 h-5 text-emerald-400" />
              <h2 className="text-base font-serif font-bold text-white">Live Storefront Component Preview</h2>
            </div>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
              Primary: Live DemoShop iFrame
            </span>
          </div>
          <p className="text-xs text-slate-300 font-sans">
            Embeds real DemoShop storefront targets in staging. Toggling applies an Action Service change with verified drift-checking and automatic state rollback.
          </p>

          <div className="flex flex-wrap gap-2 items-center">
            <select
              value={toggleFlag}
              onChange={(e) => setToggleFlag(e.target.value)}
              className="px-3 py-1.5 bg-[#06080F] border border-white/10 rounded-xl text-xs text-slate-100 font-mono focus:outline-none focus:border-emerald-500"
            >
              <option value="promo_discount_engine">Promotional Banner (promo_discount_engine)</option>
              <option value="new_checkout_flow">Modern 2-Step Checkout (new_checkout_flow)</option>
              <option value="admin_panel_ui">Admin Dashboard Nav Link (admin_panel_ui)</option>
              <option value="dark_mode_ui">Dark Mode Theme (dark_mode_ui)</option>
            </select>
            <button
              onClick={handleStagingToggle}
              disabled={toggleLoading}
              className="px-4 py-1.5 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 disabled:opacity-50 text-white font-mono font-bold text-xs rounded-xl transition flex items-center space-x-1.5 shadow-md shadow-emerald-900/20"
            >
              <Play className="w-3.5 h-3.5" />
              <span>{toggleLoading ? 'Evaluating via Action Service...' : 'Toggle in Staging & Auto-Restore'}</span>
            </button>
          </div>

          {/* Primary View: Live Demo-Shop iFrame with fallback */}
          <div className="border border-white/10 rounded-xl overflow-hidden bg-[#06080F]">
            <div className="px-3 py-1.5 bg-[#0B1020] border-b border-white/8 flex items-center justify-between text-xs text-slate-400 font-mono">
              <span className="text-[11px] text-cyan-300">http://127.0.0.1:8200/products</span>
              <span className="text-[10px] text-slate-500">Sandbox Preview Window</span>
            </div>
            <iframe
              src="http://127.0.0.1:8200/products"
              title="DemoShop Storefront Preview"
              className="w-full h-48 border-0 bg-white"
              sandbox="allow-same-origin allow-scripts"
            />
          </div>

          {toggleResult && (
            <div className="p-3 bg-[#06080F] rounded-xl border border-white/8 text-xs font-mono">
              <div className="text-emerald-400 font-semibold mb-1 flex items-center space-x-1.5">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>Action Service Staging Evaluation Verified & Restored</span>
              </div>
              <pre className="text-[11px] text-slate-300 overflow-x-auto max-h-32">
                {JSON.stringify(toggleResult, null, 2)}
              </pre>
            </div>
          )}
        </GlassPanel>
      </div>
    </div>
  )
}

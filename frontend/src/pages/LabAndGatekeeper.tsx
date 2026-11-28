import React, { useState } from 'react'
import { api } from '../api/client'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { GlassPanel, MonoLabel } from '../ui'
import {
  FlaskConical,
  Layers,
  ShieldCheck,
  CheckCircle2,
  Play,
  ExternalLink,
  Sliders,
  RotateCw,
  Smartphone,
  Tablet,
  Monitor,
  Lock,
  XCircle,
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

  // Live Viewport State
  const [previewRoute, setPreviewRoute] = useState('/products')
  const [previewViewport, setPreviewViewport] = useState<'desktop' | 'tablet' | 'mobile'>('desktop')
  const [iframeKey, setIframeKey] = useState(0)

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
      // Auto-reload the iframe preview so the updated flag behavior renders immediately
      setIframeKey((k) => k + 1)
    } catch (err: any) {
      alert(`Staging toggle failed: ${err.message}`)
    } finally {
      setToggleLoading(false)
    }
  }

  const handleReloadIframe = () => {
    setIframeKey((k) => k + 1)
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
            <FlaskConical className="w-7 h-7 text-[#CCFFFF] icon-3d-shadow" />
            <span>Security Sandbox Lab & Migration Gatekeeper</span>
          </h1>
          <p className="text-sm text-slate-300 font-sans mt-1">
            Specialized diagnostic utilities: intentional misuse simulations, database migration safety gates, and Postman drift verification.
          </p>
        </div>
        <PageHelpButton tabId="lab" />
      </div>

      {/* Primary Section: Live Storefront Component Preview & Staging Sandbox */}
      <GlassPanel className="p-6 space-y-5 border-t border-white/20">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between pb-3 border-b border-white/10 gap-3">
          <div className="flex items-center space-x-3">
            <div className="p-2 rounded-xl bg-[#1F044D] border border-[#CCFFFF]/40 shadow-inner">
              <Monitor className="w-5 h-5 text-[#CCFFFF]" />
            </div>
            <div>
              <h2 className="text-lg font-serif font-bold text-white flex items-center gap-2">
                <span>Live Storefront Component Preview</span>
                <span className="w-2 h-2 rounded-full bg-[#22C55E] animate-pulse" />
              </h2>
              <p className="text-xs text-slate-300 font-sans">
                Interactive real-time DemoShop staging viewport with automated drift verification and auto-rollback.
              </p>
            </div>
          </div>
          <div className="flex items-center space-x-2 self-start sm:self-auto">
            <span className="text-[11px] font-mono px-2.5 py-1 rounded-lg bg-[#061A12] text-[#86EFAC] border border-[#22C55E]/40 font-semibold shadow-sm">
              Target: DemoShop (127.0.0.1:8200)
            </span>
          </div>
        </div>

        {/* Staging Toggle Controls Bar */}
        <div className="p-4 rounded-xl bg-[#060A18] border border-white/12 flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-inner">
          <div className="flex flex-col sm:flex-row sm:items-center gap-3 flex-1">
            <span className="text-xs font-mono font-semibold text-slate-300 whitespace-nowrap">
              Test Flag Target:
            </span>
            <select
              value={toggleFlag}
              onChange={(e) => setToggleFlag(e.target.value)}
              className="px-3 py-2 bg-[#130031] border border-white/15 rounded-xl text-xs text-slate-100 font-mono focus:outline-none focus:border-[#CCFFFF] transition shadow-inner"
            >
              <option value="promo_discount_engine">Promotional Banner (promo_discount_engine)</option>
              <option value="new_checkout_flow">Modern 2-Step Checkout (new_checkout_flow)</option>
              <option value="admin_panel_ui">Admin Dashboard Nav Link (admin_panel_ui)</option>
              <option value="dark_mode_ui">Dark Mode Theme (dark_mode_ui)</option>
            </select>
            <span className="text-[11px] text-slate-400 font-sans hidden xl:inline">
              Simulates a temporary flag flip via Action Service with automatic restoration.
            </span>
          </div>

          <button
            onClick={handleStagingToggle}
            disabled={toggleLoading}
            className="btn-3d-action px-5 py-2.5 rounded-xl text-xs font-mono font-bold flex items-center justify-center space-x-2 disabled:opacity-50 whitespace-nowrap"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            <span>{toggleLoading ? 'Evaluating via Action Service...' : 'Toggle in Staging & Auto-Restore'}</span>
          </button>
        </div>

        {/* 3D Browser Window Frame */}
        <div className="rounded-2xl overflow-hidden border border-white/15 bg-[#030611] shadow-[0_24px_50px_rgba(0,0,0,0.65),0_0_0_1px_rgba(115,185,255,0.18)]">
          {/* Window Chroming Titlebar */}
          <div className="px-4 py-2.5 bg-gradient-to-b from-[#111A30] to-[#130031] border-b border-white/10 flex flex-wrap items-center justify-between gap-3 select-none">
            {/* Traffic light macOS dots */}
            <div className="flex items-center space-x-2">
              <span className="w-3 h-3 rounded-full bg-[#EF4444] border border-[#DC2626] shadow-[inset_0_1px_2px_rgba(255,255,255,0.4)]" />
              <span className="w-3 h-3 rounded-full bg-[#FFB686] border border-[#E49260] shadow-[inset_0_1px_2px_rgba(255,255,255,0.4)]" />
              <span className="w-3 h-3 rounded-full bg-[#22C55E] border border-[#16A34A] shadow-[inset_0_1px_2px_rgba(255,255,255,0.4)]" />
            </div>

            {/* URL Address Bar with route switcher */}
            <div className="flex-1 max-w-xl mx-auto flex items-center bg-[#050915] border border-white/12 rounded-xl px-3 py-1.5 shadow-inner">
              <Lock className="w-3.5 h-3.5 text-[#22C55E] mr-2 shrink-0" />
              <span className="text-[11px] font-mono text-slate-400 shrink-0">http://127.0.0.1:8200</span>
              <input
                type="text"
                value={previewRoute}
                onChange={(e) => setPreviewRoute(e.target.value)}
                className="bg-transparent text-[11px] font-mono text-[#CCFFFF] font-semibold focus:outline-none w-full ml-0.5"
                placeholder="/products"
              />
              <button
                onClick={handleReloadIframe}
                title="Reload Preview Frame"
                className="p-1 text-slate-400 hover:text-white rounded transition ml-1 hover:bg-white/5 active:rotate-180"
              >
                <RotateCw className="w-3 h-3" />
              </button>
            </div>

            {/* Route Quick Switches & Viewport Controls */}
            <div className="flex items-center space-x-2">
              {/* Route pills */}
              <div className="hidden lg:flex items-center space-x-1 bg-[#050915] p-0.5 rounded-lg border border-white/8 text-[10px] font-mono">
                {[
                  { label: 'Products', route: '/products' },
                  { label: 'Home', route: '/' },
                  { label: 'Checkout', route: '/checkout/new' },
                  { label: 'Admin', route: '/admin' },
                ].map((r) => (
                  <button
                    key={r.route}
                    onClick={() => setPreviewRoute(r.route)}
                    className={`px-2 py-0.5 rounded transition ${
                      previewRoute === r.route
                        ? 'bg-[#CCFFFF] text-[#0A001F] font-bold shadow-sm'
                        : 'text-slate-400 hover:text-[#CCFFFF]'
                    }`}
                  >
                    {r.label}
                  </button>
                ))}
              </div>

              {/* Viewport switchers */}
              <div className="flex items-center bg-[#1F044D] p-0.5 rounded-lg border border-[#CCFFFF]/20">
                <button
                  onClick={() => setPreviewViewport('desktop')}
                  title="Desktop Viewport (Full Width)"
                  className={`p-1.5 rounded transition ${
                    previewViewport === 'desktop' ? 'bg-[#CCFFFF] text-[#0A001F] font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Monitor className="w-3.5 h-3.5" />
                </button>
                <button
                  onClick={() => setPreviewViewport('tablet')}
                  title="Tablet Viewport (768px)"
                  className={`p-1.5 rounded transition ${
                    previewViewport === 'tablet' ? 'bg-[#CCFFFF] text-[#0A001F] font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Tablet className="w-3.5 h-3.5" />
                </button>
                <button
                  onClick={() => setPreviewViewport('mobile')}
                  title="Mobile Viewport (390px)"
                  className={`p-1.5 rounded transition ${
                    previewViewport === 'mobile' ? 'bg-[#CCFFFF] text-[#0A001F] font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Smartphone className="w-3.5 h-3.5" />
                </button>
              </div>

              {/* External window link */}
              <a
                href={`http://127.0.0.1:8200${previewRoute}`}
                target="_blank"
                rel="noopener noreferrer"
                title="Open in new window"
                className="p-1.5 text-slate-400 hover:text-[#CCFFFF] hover:bg-white/5 rounded transition"
              >
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            </div>
          </div>

          {/* IFrame Viewport Stage */}
          <div className="bg-[#130031] p-3 md:p-6 flex justify-center items-center overflow-auto min-h-[580px]">
            <div
              className={`transition-all duration-300 rounded-lg overflow-hidden bg-white shadow-2xl border border-[#CCFFFF]/30 ${
                previewViewport === 'mobile'
                  ? 'w-[390px] h-[640px]'
                  : previewViewport === 'tablet'
                    ? 'w-[768px] h-[600px]'
                    : 'w-full h-[580px]'
              }`}
            >
              <iframe
                key={`${iframeKey}-${previewRoute}`}
                src={`http://127.0.0.1:8200${previewRoute}`}
                title="DemoShop Storefront Preview"
                className="w-full h-full border-0 bg-white"
                sandbox="allow-same-origin allow-scripts allow-forms"
              />
            </div>
          </div>
        </div>

        {/* Toggle Result Callout */}
        {toggleResult && (
          <div className="p-4 bg-[#061A12] rounded-xl border border-[#22C55E]/40 text-xs font-mono shadow-md">
            <div className="text-[#86EFAC] font-semibold mb-1 flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 text-[#22C55E]" />
              <span>Action Service Staging Evaluation Verified & Auto-Restored</span>
            </div>
            <pre className="text-[11px] text-slate-300 overflow-x-auto max-h-36 pt-2 border-t border-white/8">
              {JSON.stringify(toggleResult, null, 2)}
            </pre>
          </div>
        )}
      </GlassPanel>

      {/* Diagnostic Utilities Grid: Migration Gatekeeper, Sandbox Probes & Postman Drift */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Card 1: Migration Gatekeeper */}
        <GlassPanel className="p-5 space-y-4 flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center space-x-2 pb-2 border-b border-white/8">
              <Layers className="w-5 h-5 text-[#CCFFFF]" />
              <h2 className="text-base font-serif font-bold text-white">Database Migration Gatekeeper</h2>
            </div>
            <p className="text-xs text-slate-300 font-sans">
              Verifies that database schema migrations in demo-shop SQLite DB have executed before corresponding gated flags can be enabled.
            </p>
          </div>

          <div className="space-y-3 pt-2">
            <button
              onClick={handleCheckMigration}
              disabled={gateLoading}
              className="btn-3d-primary w-full py-2.5 rounded-xl text-xs font-mono font-bold flex items-center justify-center space-x-2 disabled:opacity-50"
            >
              <ShieldCheck className="w-4 h-4" />
              <span>{gateLoading ? 'Auditing SQLite Schema...' : 'Run Migration Gate Audit'}</span>
            </button>

            {gateResult && (
              <div
                className={`p-3.5 rounded-xl border text-xs font-mono shadow-md ${
                  gateResult.status === 'pass'
                    ? 'bg-[#061A12] border-[#22C55E]/40 text-[#86EFAC]'
                    : 'bg-[#1F070A] border-[#EF4444]/40 text-[#FCA5A5]'
                }`}
              >
                <div className="flex items-center space-x-2 font-bold uppercase tracking-wider text-xs mb-1">
                  {gateResult.status === 'pass' ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-[#22C55E]" />
                  ) : (
                    <XCircle className="w-3.5 h-3.5 text-[#EF4444]" />
                  )}
                  <span>Verdict: {gateResult.status}</span>
                </div>
                <p className="text-[11px] opacity-90 font-sans">{gateResult.message}</p>
                {gateResult.unapplied_migrations?.length > 0 && (
                  <div className="mt-2 text-[#EF4444] font-mono text-[10px] pt-1 border-t border-current/20">
                    Unapplied: {gateResult.unapplied_migrations.join(', ')}
                  </div>
                )}
              </div>
            )}
          </div>
        </GlassPanel>

        {/* Card 2: Sandbox Misuse Simulator */}
        <GlassPanel className="p-5 space-y-4 flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center space-x-2 pb-2 border-b border-white/8">
              <FlaskConical className="w-5 h-5 text-[#CCFFFF]" />
              <h2 className="text-base font-serif font-bold text-white">Sandbox Misuse Simulator</h2>
            </div>
            <p className="text-xs text-slate-300 font-sans">
              Dispatches automated probes against running demo-shop to simulate flag tampering and verify guard enforcement.
            </p>
          </div>

          <div className="space-y-3 pt-2">
            <div className="flex space-x-2">
              <select
                value={scenario}
                onChange={(e) => setScenario(e.target.value)}
                className="flex-1 px-3 py-2 bg-[#130031] border border-white/15 rounded-xl text-xs text-slate-100 font-mono focus:outline-none focus:border-[#CCFFFF] shadow-inner"
              >
                <option value="payment_bypass_probe">Probe: Bypass Payment Guard</option>
                <option value="admin_api_probe">Probe: Unauthenticated Admin Stats</option>
                <option value="debug_leak_probe">Probe: Verbose Error Leaks</option>
              </select>
              <button
                onClick={handleRunSandbox}
                disabled={sandboxLoading}
                className="btn-3d-action px-4 py-2 rounded-xl text-xs font-mono font-bold flex items-center space-x-1.5 disabled:opacity-50 shrink-0"
              >
                <Play className="w-3.5 h-3.5 fill-current" />
                <span>Probe</span>
              </button>
            </div>

            {sandboxResult && (
              <div className="p-3 bg-[#130031] rounded-xl border border-white/10 text-xs font-mono space-y-2 shadow-inner">
                <div className="flex items-center justify-between text-slate-400">
                  <span>Status: <strong className="text-white">{sandboxResult.status}</strong></span>
                  {sandboxResult.probes_count !== undefined && (
                    <span className="text-[#CCFFFF] font-bold">{sandboxResult.probes_count} Probes</span>
                  )}
                </div>
                {sandboxResult.probes && sandboxResult.probes.length > 0 && (
                  <div className="space-y-1 pt-1 border-t border-white/8">
                    {sandboxResult.probes.map((p: any, i: number) => (
                      <div
                        key={i}
                        className="p-1.5 bg-[#1F044D] rounded-lg border border-white/5 flex items-center justify-between text-[11px]"
                      >
                        <span className="text-slate-200 truncate mr-2">
                          <strong className="text-[#CCFFFF] mr-1">{p.method}</strong>
                          {p.path}
                        </span>
                        <span
                          className={`font-mono text-[10px] font-bold px-1.5 py-0.5 rounded ${
                            p.status_code === 200
                              ? 'bg-rose-950/60 text-rose-300 border border-rose-500/30'
                              : 'bg-emerald-950/60 text-emerald-300 border border-emerald-500/30'
                          }`}
                        >
                          HTTP {p.status_code}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
                <pre className="text-[10px] text-slate-300 overflow-x-auto max-h-36 pt-1 border-t border-white/8">
                  {JSON.stringify(sandboxResult, null, 2)}
                </pre>
              </div>
            )}
          </div>
        </GlassPanel>

        {/* Card 3: Flag Postman Drift Verifier */}
        <GlassPanel className="p-5 space-y-4 flex flex-col justify-between">
          <div className="space-y-3">
            <div className="flex items-center space-x-2 pb-2 border-b border-white/8">
              <Sliders className="w-5 h-5 text-[#FFB686]" />
              <h2 className="text-base font-serif font-bold text-white">Flag Postman Drift Verifier</h2>
            </div>
            <p className="text-xs text-slate-300 font-sans">
              Compares live Flagsmith API response with FlagAtlas snapshot to detect unapproved dashboard edits.
            </p>
          </div>

          <div className="space-y-3 pt-2">
            <div className="flex space-x-2">
              <input
                type="text"
                value={diffFlag}
                onChange={(e) => setDiffFlag(e.target.value)}
                placeholder="e.g. payment_auth_required"
                className="flex-1 px-3 py-2 bg-[#130031] border border-white/15 rounded-xl text-xs text-slate-100 font-mono focus:outline-none focus:border-[#FFB686] shadow-inner"
              >
              </input>
              <button
                onClick={handleCheckDiff}
                disabled={diffLoading}
                className="btn-3d-action px-4 py-2 rounded-xl text-xs font-mono font-bold disabled:opacity-50 shrink-0"
              >
                Check Diff
              </button>
            </div>

            {diffResult && (
              <div className="p-3 bg-[#130031] rounded-xl border border-white/10 text-xs font-mono shadow-inner">
                <div className="flex items-center justify-between text-slate-400 mb-1">
                  <span className="text-[#FFB686] font-semibold">Diff Analysis:</span>
                  <span className="text-[10px] text-slate-500">Live API vs Snapshot</span>
                </div>
                <pre className="text-[10px] text-[#FFC7A0] overflow-x-auto max-h-36 pt-1 border-t border-white/8">
                  {JSON.stringify(diffResult, null, 2)}
                </pre>
              </div>
            )}
          </div>
        </GlassPanel>
      </div>
    </div>
  )
}

import React, { useEffect, useState } from 'react'
import { api, type SetupHealthResponse } from '../api/client'
import type { TabId } from '../components/Navbar'
import { PageHelpButton } from '../components/HelpAndGlossary'
import {
  Compass,
  CheckCircle2,
  XCircle,
  RefreshCw,
  ExternalLink,
  Play,
  BookOpen,
  FlaskConical,
  ShieldCheck,
  Store,
  ToggleRight,
} from 'lucide-react'

interface StartHereProps {
  onSelectTab: (tab: TabId) => void
  onStartTour: () => void
  onOpenGlossary: () => void
}

export const StartHere: React.FC<StartHereProps> = ({
  onSelectTab,
  onStartTour,
  onOpenGlossary,
}) => {
  const [health, setHealth] = useState<SetupHealthResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadHealth = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.getSetupHealth()
      setHealth(res)
    } catch (err: any) {
      setError(err.message || 'Failed to fetch setup health')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadHealth()
  }, [])

  const urls = health?.urls || {
    flagsmith_ui: 'http://127.0.0.1:8080',
    flagsmith_api: 'http://127.0.0.1:8000',
    demo_shop: 'http://127.0.0.1:8200',
    scenario_lab: 'http://127.0.0.1:8200/lab',
    api_docs: 'http://127.0.0.1:8100/docs',
  }

  return (
    <div className="space-y-6">
      {/* Header & Primary Action Buttons */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <Compass className="w-6 h-6 text-cyan-400" />
            <span>Start Here: FlagAtlas Onboarding & Live Setup Health</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Understand how Flagsmith, DemoShop, and FlagAtlas fit together, verify every service is green, and launch the guided tour.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <PageHelpButton tabId="start" />
          <button
            onClick={onStartTour}
            className="px-3.5 py-1.5 bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white text-xs font-semibold rounded-md shadow flex items-center space-x-1.5 transition"
          >
            <Play className="w-3.5 h-3.5" />
            <span>Run Guided Tour</span>
          </button>
          <button
            onClick={onOpenGlossary}
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <BookOpen className="w-3.5 h-3.5 text-cyan-400" />
            <span>Glossary</span>
          </button>
        </div>
      </div>

      {/* 3 Short Paragraphs: What Flagsmith Is, What FlagAtlas Adds, How They Connect */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-slate-900 rounded-xl border border-slate-800 p-5 space-y-2">
          <div className="flex items-center space-x-2 text-cyan-400 font-bold text-sm">
            <ToggleRight className="w-5 h-5" />
            <span>1. What Flagsmith Is</span>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed">
            Flagsmith is a live control panel of feature switches, remote config values, user segments, and A/B experiments.
            Flipping a switch changes app behavior in seconds without redeploying code—which also means a single bad click in
            Flagsmith can expose an unprotected route or leak a key.
          </p>
        </div>

        <div className="bg-slate-900 rounded-xl border border-slate-800 p-5 space-y-2">
          <div className="flex items-center space-x-2 text-indigo-400 font-bold text-sm">
            <ShieldCheck className="w-5 h-5" />
            <span>2. What FlagAtlas Adds</span>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed">
            Open-source Flagsmith omits audit logs, change approvals, and code impact maps. FlagAtlas adds a SHA-256
            hash-chained ledger, YAML policy checks with auto-revert + loop guard, masked Leak Radar, code-to-route maps,
            a read-only local AI Copilot, and the guarded 4-step Action Service.
          </p>
        </div>

        <div className="bg-slate-900 rounded-xl border border-slate-800 p-5 space-y-2">
          <div className="flex items-center space-x-2 text-emerald-400 font-bold text-sm">
            <Store className="w-5 h-5" />
            <span>3. How They Connect</span>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed">
            <strong>DemoShop</strong> evaluates flags using the official Flagsmith Python SDK. Direct changes in Flagsmith
            reach FlagAtlas via webhooks and polling. Whenever you fix a flag inside FlagAtlas, the Action Service is the
            only component that writes back to Flagsmith—with preview, diff-hash approval, drift check, and verification.
          </p>
        </div>
      </div>

      {/* Quick Launch Links */}
      <div className="bg-slate-900 rounded-xl border border-slate-800 p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs text-slate-300">
          <strong>3-Tab Demo Workspace:</strong> Keep Flagsmith UI, DemoShop / Scenario Lab, and FlagAtlas open side-by-side.
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            href={urls.flagsmith_ui}
            target="_blank"
            rel="noopener noreferrer"
            className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold rounded flex items-center space-x-1.5 transition"
          >
            <span>Open Flagsmith UI</span>
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
          <a
            href={urls.demo_shop}
            target="_blank"
            rel="noopener noreferrer"
            className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold rounded flex items-center space-x-1.5 transition"
          >
            <span>Open DemoShop</span>
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
          <a
            href={urls.scenario_lab}
            target="_blank"
            rel="noopener noreferrer"
            className="px-3 py-1.5 bg-amber-600 hover:bg-amber-500 text-white text-xs font-semibold rounded flex items-center space-x-1.5 transition"
          >
            <FlaskConical className="w-3.5 h-3.5" />
            <span>Open Scenario Lab</span>
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
          <a
            href="http://127.0.0.1:8100/api/setup/docs/DEMO_FLOW.md"
            target="_blank"
            rel="noopener noreferrer"
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-cyan-300 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <BookOpen className="w-3.5 h-3.5" />
            <span>Demo Flow Guide</span>
            <ExternalLink className="w-3 h-3" />
          </a>
          <a
            href="http://127.0.0.1:8100/api/setup/docs/FLAGSMITH_101.md"
            target="_blank"
            rel="noopener noreferrer"
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-indigo-300 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <span>Flagsmith 101</span>
            <ExternalLink className="w-3 h-3" />
          </a>
          <button
            onClick={() => onSelectTab('inventory')}
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-cyan-300 text-xs font-semibold rounded border border-slate-700 transition"
          >
            Go to Inventory &rarr;
          </button>
        </div>
      </div>

      {/* Live Setup Checklist */}
      <div className="bg-slate-900 rounded-xl border border-slate-800 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold uppercase tracking-wider text-white">
              Live Setup Checklist
            </h2>
            <p className="text-xs text-slate-400">
              Every core service should be green before running Scenarios 1–8 (follow{' '}
              <code className="text-cyan-300 bg-slate-800 px-1 py-0.5 rounded">docs/DEMO_FLOW.md</code>{' '}
              &amp;{' '}
              <code className="text-cyan-300 bg-slate-800 px-1 py-0.5 rounded">docs/FLAGSMITH_101.md</code>).
            </p>
          </div>
          <button
            onClick={loadHealth}
            disabled={loading}
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Re-check All</span>
          </button>
        </div>

        {error && (
          <div className="p-3 rounded bg-rose-950/60 border border-rose-800 text-rose-200 text-xs">
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {(health?.checks || []).map((chk) => (
            <div
              key={chk.id}
              className={`p-3.5 rounded-lg border text-xs flex items-start space-x-3 ${
                chk.ok
                  ? 'bg-slate-950 border-emerald-900/60'
                  : 'bg-rose-950/30 border-rose-800'
              }`}
            >
              {chk.ok ? (
                <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
              ) : (
                <XCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
              )}
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-white">{chk.label}</span>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                      chk.ok
                        ? 'bg-emerald-950 text-emerald-300 border border-emerald-800'
                        : 'bg-rose-950 text-rose-300 border border-rose-800'
                    }`}
                  >
                    {chk.status_text}
                  </span>
                </div>
                <div className="text-[11px] text-slate-400 font-mono truncate mt-1">{chk.detail}</div>
                {!chk.ok && (
                  <div className="text-[11px] text-amber-300 mt-1.5">
                    Fix: <span className="font-mono">{chk.fix_hint}</span>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

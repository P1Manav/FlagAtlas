import React, { useState } from 'react'
import { driver } from 'driver.js'
import 'driver.js/dist/driver.css'
import { HelpCircle, BookOpen, X, ExternalLink, FlaskConical } from 'lucide-react'
import type { TabId } from './Navbar'

export interface PageHelpMeta {
  title: string
  what: string
  why: string
  howToPopulate: string
  scenarioHint?: string
}

export const PAGE_HELP: Record<TabId, PageHelpMeta> = {
  start: {
    title: 'Start Here & Setup Checklist',
    what: 'Shows a beginner overview of Flagsmith + FlagAtlas and checks every local service (Flagsmith API/UI, seed, webhook, collector, DemoShop, AI, and ledger) live.',
    why: 'Confirms everything is wired up before you toggle flags or run security demos.',
    howToPopulate: 'Runs automatically on page load. Click Re-check All after starting services or seeding.',
  },
  inventory: {
    title: 'Feature Flag Inventory & Dossier',
    what: 'Lists every flag synchronized from Flagsmith across development, staging, and production, with risk scores, owners, and a slide-out code Dossier.',
    why: 'Open-source Flagsmith shows toggles per environment but does not score risk or map which Python/JS/HTML lines check each flag.',
    howToPopulate: 'Populated automatically from Flagsmith seed + collector sync. Click any row for its Dossier or any ON/OFF pill to open Action Service.',
  },
  flow: {
    title: 'Interactive Flow Routes',
    what: 'Maps DemoShop pages (/, /products, /checkout/old, /checkout/new, /payment, /admin) and the flags guarding them, colored active, blocked, unreachable, or vulnerable.',
    why: 'Shows the user-journey blast radius of a flag toggle before or after you change it.',
    howToPopulate: 'Derived from the code scanner and Flagsmith states. Click any node to simulate flipping its flag, or run Scenario 1 to turn /payment vulnerable.',
    scenarioHint: 'Scenario 1 turns /payment vulnerable (fuchsia).',
  },
  attack: {
    title: 'Attack Surface & Endpoint Correlation',
    what: 'Three-tier map from flags -> source files -> endpoints, plus live HTTP probes against DemoShop.',
    why: 'Catches UI-hidden / API-open flaws where hiding a button in the UI leaves the backend API route open.',
    howToPopulate: 'Run Scenario 4 in Scenario Lab (or keep admin_panel_ui=OFF & admin_api_guard=OFF) and click Rerun Live Security Probes.',
    scenarioHint: 'Scenario 4 demonstrates the UI-hidden / API-open flaw on /admin/stats.',
  },
  experiments: {
    title: 'Experiment Guard & Multivariate Safety',
    what: 'Audits multivariate percentage splits, variant value credential leaks, and sensitive audience targeting.',
    why: 'Flagsmith supports multivariate flags, but misallocated splits (sum != 100%) or unmasked tokens in variants create production risks.',
    howToPopulate: 'Automatically audits all multivariate flags and segment overrides across environments.',
    scenarioHint: 'Inspect checkout_banner_experiment (80% allocation with leaked staging token) vs checkout_button_color (50/50 clean).',
  },
  timeline: {
    title: 'Cryptographic Change Timeline & Ledger',
    what: 'Playable chronological logbook of every flag discovery, edit, Action Service approval/apply, and policy auto-revert, chained with SHA-256 hashes.',
    why: 'OSS Flagsmith has no audit log. Each ledger block hashes all fields plus the previous block hash so silent tampering breaks the chain.',
    howToPopulate: 'Populated on sync, Action Service runs, and scenarios. Click Verify Ledger Chain, or run Scenario 8 to test tamper detection on a safe DB copy.',
    scenarioHint: 'Scenario 8 tampers with a copy of the DB so Verify Ledger Copy catches the exact broken sequence number.',
  },
  leaks: {
    title: 'Leak Radar & Exposure Map',
    what: 'Scans flag values, descriptions, and DemoShop code for secrets, PII, and unreleased codenames, strictly masking every secret (sk_test_***).',
    why: 'Flags marked client-visible are sent over public client SDK keys to every browser.',
    howToPopulate: 'Seeded leaks appear immediately; run Scenario 1 in Scenario Lab to inject a fresh synthetic key into a client-visible flag.',
    scenarioHint: 'Scenario 1 injects a synthetic sk_test_* key.',
  },
  policies: {
    title: 'Policy Violation Board',
    what: 'Evaluates declarative YAML rules (policies/default.yaml) such as forbidding debug_mode in production, requiring payment_auth_required, and B-needs-A dependencies.',
    why: 'Detects risky changes made directly in Flagsmith and triggers Action Service auto-reverts (with loop guard) where configured.',
    howToPopulate: 'Run Scenarios 1, 2, 3, or 4 in Scenario Lab (http://127.0.0.1:8200/lab). Repeat Scenario 2 three times to see the loop guard.',
    scenarioHint: 'Scenarios 1, 2, 3, and 4 each trigger specific policy rules.',
  },
  ai: {
    title: 'Local AI Copilot',
    what: 'Strictly read-only assistant backed by local BM25 retrieval + optional local Ollama (zero cloud API calls), answering with clickable file:line citations.',
    why: 'Helps operators understand flag risks and code usage without ever letting an AI mutate Flagsmith.',
    howToPopulate: 'Ask about any flag (e.g. "What is the security risk of payment_auth_required being off?"). Works with Ollama or deterministic template fallback.',
  },
  incidents: {
    title: 'Incident Correlation & Root Cause Analysis',
    what: 'Correlates DemoShop error bursts with recent flag changes using temporal proximity and code-scanner route matching, proposing a rollback via Action Service.',
    why: 'Helps pinpoint which recent flag flip happened right before an endpoint started failing (correlation, not proof).',
    howToPopulate: 'Open Scenario Lab and run Scenario 5 (or Scenario 1 followed by hitting /api/simulate-error on /payment).',
    scenarioHint: 'Scenario 5 creates an error burst on /payment after flipping payment_auth_required.',
  },
  constellation: {
    title: 'Constellation Map (2D/3D)',
    what: 'Interactive 2D/3D force-directed graph linking flags by policy dependencies, shared endpoints, and shared tags, colored by risk score.',
    why: 'Reveals tightly coupled flags and ownerless flags (hollow amber ring) at a glance.',
    howToPopulate: 'Populated automatically from synced flags, policies, and code references. Switch between 2D and 3D using the toggle button.',
  },
  access: {
    title: 'Access, Roles & Master Key Governance',
    what: 'Lists real Flagsmith Admin API users, permission groups, and master/server/client keys, flagging dormant or excessive admins.',
    why: 'Surfaces who holds admin keys while honestly disclosing OSS Flagsmith limits (no last_used timestamps).',
    howToPopulate: 'Populated automatically from Flagsmith Admin API and .env keys.',
  },
  targeting: {
    title: 'Targeting, Segments & Trait Privacy',
    what: 'Evaluates seeded synthetic identities against Flagsmith segments and flags sensitive PII traits (medical, health, income, age, salary).',
    why: 'Prevents accidental targeting on regulated personal attributes.',
    howToPopulate: 'Baseline segments appear immediately; run Scenario 6 in Scenario Lab to add a sensitive medical/salary segment.',
    scenarioHint: 'Scenario 6 adds a segment targeting medical_condition and salary_band.',
  },
  lab: {
    title: 'Preview, Sandbox & Migration Gatekeeper',
    what: 'Runs localhost-allowlisted misuse probes against DemoShop, Postman flag-diff checks, staging component previews, and SQLite schema migration checks.',
    why: 'Blocks enabling flags whose required database migrations have not yet run.',
    howToPopulate: 'Click Run Migration Gate Audit, run a Sandbox Probe, or run Scenario 7 in Scenario Lab.',
    scenarioHint: 'Scenario 7 tests the Migration Gatekeeper block on unapplied_db_schema_gate.',
  },
}

export const GLOSSARY_TERMS: { term: string; meaning: string }[] = [
  { term: 'Flag', meaning: 'An on/off switch for a feature (e.g. dark_mode_ui) evaluated at runtime without redeploying code.' },
  { term: 'Environment', meaning: 'A separate set of switches: development, staging, and production. Production is the live customer environment.' },
  { term: 'Remote config', meaning: 'A flag that carries a value (like rate_limit_rpm = 60 or fraud_scoring_strict = 0.75), not just on/off.' },
  { term: 'Segment', meaning: 'A group of users defined by trait rules (such as vip_customers or beta_testers) who receive overridden flag values.' },
  { term: 'Identity / trait', meaning: 'One user identifier (e.g. user_alice_vip) and facts about them (tier = vip).' },
  { term: 'A/B test (multivariate)', meaning: 'A flag with multiple percentage-allocated variants, like checkout_banner_experiment.' },
  { term: 'Webhook', meaning: 'Flagsmith sending an HMAC-signed HTTP POST to FlagAtlas immediately when a flag changes.' },
  { term: 'Ledger', meaning: "FlagAtlas's append-only SQLite logbook. Each entry binds all columns plus the previous entry_hash into a SHA-256 chain." },
  { term: 'diff_hash', meaning: 'A SHA-256 fingerprint of an exact planned change. You approve that exact fingerprint so nothing else can slip through.' },
  { term: 'Policy', meaning: 'A declarative YAML rule (policies/default.yaml) such as "payment protection must stay ON in production".' },
  { term: 'Violation', meaning: 'A policy rule that is currently broken by a live Flagsmith flag state.' },
  { term: 'Drift', meaning: 'The flag changed in Flagsmith after you previewed your fix. FlagAtlas refuses with HTTP 409 Conflict and asks you to preview again.' },
  { term: 'Auto-revert', meaning: 'FlagAtlas puts a forbidden flag back via Action Service automatically (e.g. debug_mode in production), protected by a loop guard.' },
]

export const PageHelpButton: React.FC<{ tabId: TabId }> = ({ tabId }) => {
  const [open, setOpen] = useState(false)
  const meta = PAGE_HELP[tabId]

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="px-2.5 py-1.5 bg-slate-800 hover:bg-slate-700 text-cyan-300 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
      >
        <HelpCircle className="w-3.5 h-3.5" />
        <span>What am I looking at?</span>
      </button>

      {open && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex justify-end">
          <div className="w-full max-w-md bg-slate-900 border-l border-slate-800 p-6 text-slate-100 flex flex-col justify-between shadow-2xl">
            <div className="space-y-4">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <div className="flex items-center space-x-2">
                  <HelpCircle className="w-5 h-5 text-cyan-400" />
                  <h2 className="text-lg font-bold">{meta.title}</h2>
                </div>
                <button onClick={() => setOpen(false)} className="p-1 text-slate-400 hover:text-white">
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="space-y-3 text-xs leading-relaxed">
                <div className="p-3 bg-slate-950 rounded-lg border border-slate-800">
                  <div className="text-cyan-400 font-bold uppercase text-[10px] mb-1">What this shows</div>
                  <p className="text-slate-300">{meta.what}</p>
                </div>
                <div className="p-3 bg-slate-950 rounded-lg border border-slate-800">
                  <div className="text-indigo-400 font-bold uppercase text-[10px] mb-1">Why it matters</div>
                  <p className="text-slate-300">{meta.why}</p>
                </div>
                <div className="p-3 bg-slate-950 rounded-lg border border-slate-800">
                  <div className="text-emerald-400 font-bold uppercase text-[10px] mb-1">How to make data appear</div>
                  <p className="text-slate-300">{meta.howToPopulate}</p>
                </div>
              </div>

              {meta.scenarioHint && (
                <a
                  href="http://127.0.0.1:8200/lab"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center justify-between p-3 rounded-lg bg-amber-950/40 border border-amber-800 text-amber-200 text-xs hover:bg-amber-950/70 transition"
                >
                  <div className="flex items-center space-x-2">
                    <FlaskConical className="w-4 h-4 text-amber-400 shrink-0" />
                    <span>{meta.scenarioHint} Open Scenario Lab</span>
                  </div>
                  <ExternalLink className="w-3.5 h-3.5" />
                </a>
              )}
            </div>

            <button
              onClick={() => setOpen(false)}
              className="w-full py-2 bg-slate-800 hover:bg-slate-700 rounded text-xs font-semibold"
            >
              Got it
            </button>
          </div>
        </div>
      )}
    </>
  )
}

export const GlossaryDrawer: React.FC<{ isOpen: boolean; onClose: () => void }> = ({ isOpen, onClose }) => {
  if (!isOpen) return null
  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex justify-end">
      <div className="w-full max-w-lg bg-slate-900 border-l border-slate-800 p-6 text-slate-100 flex flex-col h-full shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
          <div className="flex items-center space-x-2">
            <BookOpen className="w-5 h-5 text-cyan-400" />
            <h2 className="text-lg font-bold">Flagsmith & FlagAtlas Glossary</h2>
          </div>
          <button onClick={onClose} className="p-1 text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto space-y-2.5 pr-1">
          {GLOSSARY_TERMS.map((item) => (
            <div key={item.term} className="p-3 bg-slate-950 rounded-lg border border-slate-800 text-xs">
              <div className="font-mono font-bold text-cyan-300 mb-0.5">{item.term}</div>
              <div className="text-slate-300 leading-relaxed">{item.meaning}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

export function runGuidedTour(onSelectTab: (tab: TabId) => void): void {
  const steps = [
    {
      element: '#nav-tab-start',
      tab: 'start' as TabId,
      popover: {
        title: '1. Start Here & Live Health',
        description: 'Begin here to verify Flagsmith (:8080), DemoShop (:8200), Scenario Lab, Collector sync, and the SHA-256 ledger are all green.',
      },
    },
    {
      element: '#nav-tab-inventory',
      tab: 'inventory' as TabId,
      popover: {
        title: '2. Inventory & Code Dossier',
        description: 'Every Flagsmith flag with risk scoring and code references. Click any flag row to open its Dossier, or click a state pill to stage a guarded change.',
      },
    },
    {
      element: '#btn-action-service',
      tab: 'inventory' as TabId,
      popover: {
        title: '3. The Guarded Action Service',
        description: 'The ONLY path FlagAtlas uses to write to Flagsmith: Preview -> Approve SHA-256 diff_hash -> Apply with Drift Check -> Verify & Undo.',
      },
    },
    {
      element: '#nav-tab-flow',
      tab: 'flow' as TabId,
      popover: {
        title: '4. Flow Routes & Attack Surface',
        description: 'See how DemoShop routes are guarded by flags, simulate toggles safely, and detect UI-hidden / API-open endpoints.',
      },
    },
    {
      element: '#nav-tab-timeline',
      tab: 'timeline' as TabId,
      popover: {
        title: '5. Tamper-Proof Change Timeline',
        description: 'Every change is chained with SHA-256 hashes. Click Verify Ledger Chain (or run Scenario 8 on a DB copy) to prove history.',
      },
    },
    {
      element: '#nav-tab-policies',
      tab: 'policies' as TabId,
      popover: {
        title: '6. Policy Board, Leak Radar & Incidents',
        description: 'Run Scenarios 1-5 in DemoShop Scenario Lab (127.0.0.1:8200/lab) and watch Policy Board, Leak Radar, and Incidents light up.',
      },
    },
    {
      element: '#nav-tab-ai',
      tab: 'ai' as TabId,
      popover: {
        title: '7. Local Read-Only AI Copilot',
        description: 'Ask security questions using local Ollama or template fallback with clickable file:line citations. Never mutates Flagsmith.',
      },
    },
  ]

  const d = driver({
    showProgress: true,
    animate: true,
    steps: steps.map((s) => ({
      element: s.element,
      popover: {
        ...s.popover,
        onNextClick: () => {
          onSelectTab(s.tab)
          d.moveNext()
        },
      },
    })),
  })
  onSelectTab('start')
  setTimeout(() => d.drive(), 150)
}

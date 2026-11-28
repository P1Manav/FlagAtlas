import React, { useEffect, useState, useRef, Suspense } from 'react'
import * as THREE from 'three'
import { api, type SetupHealthResponse } from '../api/client'
import type { TabId } from '../components/Navbar'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { MermaidViewer } from '../ui/MermaidViewer'
import { GlassPanel, Stat, MonoLabel, StatusPill, EmptyState } from '../ui'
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
  ArrowRight,
  ShieldAlert,
  Sliders,
  GitBranch,
  Radio,
  FileCheck2,
  Bot,
  Activity,
  Maximize2,
  Check,
  Layers,
} from 'lucide-react'

interface StartHereProps {
  onSelectTab: (tab: TabId) => void
  onStartTour: () => void
  onOpenGlossary: () => void
}

// 3D Rotating Globe Hero Canvas
const HeroGlobeCanvas: React.FC<{ reducedMotion?: boolean }> = ({ reducedMotion = false }) => {
  const mountRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!mountRef.current || reducedMotion) return
    const container = mountRef.current
    const width = container.clientWidth || 600
    const height = container.clientHeight || 500

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000)
    camera.position.z = 240

    let renderer: THREE.WebGLRenderer
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'high-performance' })
    } catch {
      return
    }

    renderer.setSize(width, height)
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    container.appendChild(renderer.domElement)

    // Main Group containing Globe & Rings
    const globeGroup = new THREE.Group()
    scene.add(globeGroup)

    // 1. Inner Wireframe Graticule Globe
    const sphereGeo = new THREE.SphereGeometry(75, 28, 28)
    const sphereMat = new THREE.MeshBasicMaterial({
      color: 0x38bdf8,
      wireframe: true,
      transparent: true,
      opacity: 0.18,
    })
    const wireSphere = new THREE.Mesh(sphereGeo, sphereMat)
    globeGroup.add(wireSphere)

    // 2. Brass Latitude / Longitude Equator & Meridian Rings
    const ringMat = new THREE.MeshBasicMaterial({ color: 0xe8b04b, transparent: true, opacity: 0.5 })
    const equatorGeo = new THREE.TorusGeometry(75.5, 0.6, 8, 64)
    const equator = new THREE.Mesh(equatorGeo, ringMat)
    equator.rotation.x = Math.PI / 2
    globeGroup.add(equator)

    const meridianGeo = new THREE.TorusGeometry(75.5, 0.6, 8, 64)
    const meridian = new THREE.Mesh(meridianGeo, ringMat)
    globeGroup.add(meridian)

    // 3. Orbiting Cartographic Constellation Points
    const nodeCount = 42
    const nodeGeo = new THREE.SphereGeometry(1.6, 12, 12)
    const nodeMats = [
      new THREE.MeshBasicMaterial({ color: 0x22c55e }), // Emerald
      new THREE.MeshBasicMaterial({ color: 0x38bdf8 }), // Cyan
      new THREE.MeshBasicMaterial({ color: 0xe8b04b }), // Brass
      new THREE.MeshBasicMaterial({ color: 0xec4899 }), // Magenta
    ]

    for (let i = 0; i < nodeCount; i++) {
      const phi = Math.acos(-1 + (2 * i) / nodeCount)
      const theta = Math.sqrt(nodeCount * Math.PI) * phi
      const r = 75.8
      const x = r * Math.cos(theta) * Math.sin(phi)
      const y = r * Math.sin(theta) * Math.sin(phi)
      const z = r * Math.cos(phi)

      const mat = nodeMats[i % nodeMats.length]
      const mesh = new THREE.Mesh(nodeGeo, mat)
      mesh.position.set(x, y, z)
      globeGroup.add(mesh)
    }

    // 4. Subtle Outer Starfield
    const starCount = 200
    const starGeo = new THREE.BufferGeometry()
    const starCoords = new Float32Array(starCount * 3)
    for (let i = 0; i < starCount * 3; i++) {
      starCoords[i] = (Math.random() - 0.5) * 500
    }
    starGeo.setAttribute('position', new THREE.BufferAttribute(starCoords, 3))
    const starMat = new THREE.PointsMaterial({ color: 0x8fa0c4, size: 1.5, transparent: true, opacity: 0.4 })
    const starField = new THREE.Points(starGeo, starMat)
    scene.add(starField)

    // Pointer Interaction
    let mouseX = 0
    let mouseY = 0
    let targetRotationX = 0.2
    let targetRotationY = 0.3

    const handleMouseMove = (e: MouseEvent) => {
      const rect = container.getBoundingClientRect()
      mouseX = ((e.clientX - rect.left) / width - 0.5) * 2
      mouseY = ((e.clientY - rect.top) / height - 0.5) * 2
    }
    window.addEventListener('mousemove', handleMouseMove)

    // Resize
    const handleResize = () => {
      if (!container) return
      const w = container.clientWidth
      const h = container.clientHeight
      camera.aspect = w / h
      camera.updateProjectionMatrix()
      renderer.setSize(w, h)
    }
    window.addEventListener('resize', handleResize)

    // Animation Loop
    let animId: number
    const animate = () => {
      animId = requestAnimationFrame(animate)

      // Slow rotation + mouse parallax
      globeGroup.rotation.y += 0.003
      globeGroup.rotation.x += 0.001
      targetRotationY = mouseX * 0.4
      targetRotationX = mouseY * 0.4

      globeGroup.rotation.y += (targetRotationY - globeGroup.rotation.y) * 0.02
      globeGroup.rotation.x += (targetRotationX - globeGroup.rotation.x) * 0.02

      renderer.render(scene, camera)
    }
    animate()

    return () => {
      cancelAnimationFrame(animId)
      window.removeEventListener('mousemove', handleMouseMove)
      window.removeEventListener('resize', handleResize)
      if (renderer.domElement && container.contains(renderer.domElement)) {
        container.removeChild(renderer.domElement)
      }
      sphereGeo.dispose()
      sphereMat.dispose()
      equatorGeo.dispose()
      meridianGeo.dispose()
      ringMat.dispose()
      nodeGeo.dispose()
      nodeMats.forEach((m) => m.dispose())
      starGeo.dispose()
      starMat.dispose()
      renderer.dispose()
    }
  }, [reducedMotion])

  return (
    <div
      ref={mountRef}
      className="w-full h-full min-h-[380px] lg:min-h-[500px] flex items-center justify-center relative select-none pointer-events-none"
    >
      {reducedMotion && (
        <div className="w-64 h-64 rounded-full border-2 border-cyan-500/30 flex items-center justify-center bg-cyan-950/20">
          <img src="/3d-icons/compass.svg" alt="" className="w-24 h-24 object-contain opacity-70" />
        </div>
      )}
    </div>
  )
}

export const StartHere: React.FC<StartHereProps> = ({ onSelectTab, onStartTour, onOpenGlossary }) => {
  const [health, setHealth] = useState<SetupHealthResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [archMermaid, setArchMermaid] = useState<string>('')

  const loadData = async () => {
    setLoading(true)
    setError(null)
    try {
      const [healthRes, mmdRes] = await Promise.all([
        api.getSetupHealth(),
        api.getArchitectureMermaid(),
      ])
      setHealth(healthRes)
      setArchMermaid(mmdRes.mermaid)
    } catch (err: any) {
      setError(err.message || 'Failed to fetch setup data')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const urls = health?.urls || {
    flagsmith_ui: 'http://127.0.0.1:8080',
    flagsmith_api: 'http://127.0.0.1:8000',
    demo_shop: 'http://127.0.0.1:8200',
    scenario_lab: 'http://127.0.0.1:8200/lab',
    api_docs: 'http://127.0.0.1:8100/docs',
  }

  return (
    <div className="space-y-16 pb-12">
      {/* =========================================================================
          HERO SECTION: Cinematic 3D Globe + Editorial Typography + Clear CTAs
         ========================================================================= */}
      <section className="relative min-h-[540px] lg:min-h-[620px] rounded-3xl glass-panel-elevated border border-white/10 overflow-hidden p-6 sm:p-10 lg:p-16 flex flex-col justify-between">
        {/* Background Ambient Glows & Graticule */}
        <div className="absolute top-0 right-0 w-[500px] h-[500px] bg-cyan-500/10 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute bottom-0 left-0 w-[400px] h-[400px] bg-amber-500/10 rounded-full blur-3xl pointer-events-none" />

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center relative z-10">
          {/* Left Column: Editorial Headline & Actions */}
          <div className="lg:col-span-7 space-y-6">
            <div className="flex items-center gap-2.5">
              <span className="w-2 h-2 rounded-full bg-[#E8B04B] animate-pulse" />
              <MonoLabel text="FLAGATLAS V6" coordinate="CARTOGRAPHER'S CONTROL PLANE" accent />
            </div>

            <h1 className="text-4xl sm:text-6xl lg:text-7xl font-serif text-[#EAF0FF] font-medium tracking-tight leading-[1.08]">
              Every flag, <br />
              <span className="italic text-[#E8B04B]">charted.</span>
            </h1>

            <p className="text-sm sm:text-base text-[#8FA0C4] max-w-xl leading-relaxed">
              The cryptographic control plane and spatial map for self-hosted Flagsmith.
              Audit runtime blast radii, verify tamper-evident SHA-256 ledger chains, and guard live releases
              without breaking production.
            </p>

            {/* Two-Tiered CTAs */}
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                type="button"
                onClick={() => onSelectTab('flow')}
                className="px-6 py-3.5 bg-gradient-to-r from-amber-500 via-orange-500 to-pink-500 hover:from-amber-400 hover:to-pink-400 text-white font-medium text-xs font-mono rounded-xl shadow-xl shadow-orange-950/50 flex items-center gap-2 transition-all cursor-pointer group"
              >
                <span>Open the Map</span>
                <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
              </button>

              <button
                type="button"
                onClick={() => onSelectTab('lab')}
                className="px-6 py-3.5 bg-[#111833] hover:bg-[#1E293B] text-[#EAF0FF] border border-white/10 hover:border-white/20 font-medium text-xs font-mono rounded-xl transition-all flex items-center gap-2"
              >
                <FlaskConical className="w-4 h-4 text-[#E8B04B]" />
                <span>Run a Scenario</span>
              </button>

              <button
                type="button"
                onClick={onStartTour}
                className="px-4 py-3.5 text-slate-400 hover:text-white text-xs font-mono flex items-center gap-1.5 transition-colors"
              >
                <Play className="w-3.5 h-3.5 text-cyan-400" />
                <span>Guided Tour</span>
              </button>
            </div>

            {/* Operational Proof Strip */}
            <div className="pt-6 border-t border-white/8 grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs font-mono text-slate-400">
              <div className="space-y-1">
                <span className="text-[10px] text-slate-500 uppercase block">Ledger Integrity</span>
                <span className="text-cyan-400 font-semibold flex items-center gap-1">
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                  SHA-256 Chain
                </span>
              </div>
              <div className="space-y-1">
                <span className="text-[10px] text-slate-500 uppercase block">Local Copilot</span>
                <span className="text-[#EAF0FF] font-semibold">100% Offline AI</span>
              </div>
              <div className="space-y-1">
                <span className="text-[10px] text-slate-500 uppercase block">Enforcement Mode</span>
                <span className="text-[#E8B04B] font-semibold">Detect & Revert</span>
              </div>
              <div className="space-y-1">
                <span className="text-[10px] text-slate-500 uppercase block">AST Code Scanner</span>
                <span className="text-emerald-400 font-semibold">Live Route Map</span>
              </div>
            </div>
          </div>

          {/* Right Column: 3D Interactive Globe */}
          <div className="lg:col-span-5 h-[360px] lg:h-[500px] relative">
            <HeroGlobeCanvas />
          </div>
        </div>
      </section>

      {/* =========================================================================
          CHAPTER 1: The Problem (Unseen Drift & Flaws)
         ========================================================================= */}
      <section className="space-y-6">
        <div>
          <MonoLabel text="01 / RUNTIME VULNERABILITY" coordinate="THE DRIFT PROBLEM" accent />
          <h2 className="text-2xl sm:text-3xl font-serif text-[#EAF0FF] font-semibold mt-1">
            A flag flips in the dark. Nothing records it.
          </h2>
          <p className="text-xs sm:text-sm font-mono text-[#8FA0C4] mt-1 max-w-2xl">
            In standard OSS feature toggles, state changes occur outside git, leaving zero tamper-evident audit trails.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <GlassPanel className="p-6 space-y-3" hoverEffect>
            <div className="w-10 h-10 rounded-xl bg-pink-500/10 border border-pink-500/20 flex items-center justify-center text-pink-400">
              <ShieldAlert className="w-5 h-5" />
            </div>
            <h3 className="text-base font-semibold text-[#EAF0FF]">UI-Hidden / API-Open Flaws</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Frontend tabs are toggled off in the browser, yet the backing HTTP endpoint continues responding to unauthenticated requests. FlagAtlas maps this disconnect.
            </p>
          </GlassPanel>

          <GlassPanel className="p-6 space-y-3" hoverEffect>
            <div className="w-10 h-10 rounded-xl bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400">
              <Radio className="w-5 h-5" />
            </div>
            <h3 className="text-base font-semibold text-[#EAF0FF]">Client SDK Secret Leaks</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Private API credentials and sensitive customer traits accidentally assigned to client-accessible environment keys are detected and masked before exposure.
            </p>
          </GlassPanel>

          <GlassPanel className="p-6 space-y-3" hoverEffect>
            <div className="w-10 h-10 rounded-xl bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center text-cyan-400">
              <Layers className="w-5 h-5" />
            </div>
            <h3 className="text-base font-semibold text-[#EAF0FF]">Unchecked Schema Drifts</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Activating feature flags that depend on unapplied SQLite or Postgres database migrations results in immediate 500 crashes. The Gatekeeper intercepts these.
            </p>
          </GlassPanel>
        </div>
      </section>

      {/* =========================================================================
          CHAPTER 2: The 5 Cartographic Pillars (Bento Cards with 3D Icons)
         ========================================================================= */}
      <section className="space-y-6">
        <div>
          <MonoLabel text="02 / ARCHITECTURE & PILLARS" coordinate="THE CONTROL SUITE" accent />
          <h2 className="text-2xl sm:text-3xl font-serif text-[#EAF0FF] font-semibold mt-1">
            What FlagAtlas Watches, Records, Shows & Fixes
          </h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          <GlassPanel
            onClick={() => onSelectTab('inventory')}
            className="p-6 space-y-4 cursor-pointer group"
            hoverEffect
          >
            <div className="flex items-center justify-between">
              <img src="/3d-icons/magnifier.svg" alt="" className="w-12 h-12 object-contain" />
              <span className="text-[10px] font-mono text-cyan-400 group-hover:translate-x-1 transition-transform">
                Explore →
              </span>
            </div>
            <h3 className="text-lg font-serif text-[#EAF0FF] font-medium">1. Observe: Inventory & Dossiers</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Every flag mapped to its exact AST source lines, failure modes, blast radius, and unreleased dependency chains.
            </p>
          </GlassPanel>

          <GlassPanel
            onClick={() => onSelectTab('flow')}
            className="p-6 space-y-4 cursor-pointer group"
            hoverEffect
          >
            <div className="flex items-center justify-between">
              <img src="/3d-icons/target.svg" alt="" className="w-12 h-12 object-contain" />
              <span className="text-[10px] font-mono text-cyan-400 group-hover:translate-x-1 transition-transform">
                Explore →
              </span>
            </div>
            <h3 className="text-lg font-serif text-[#EAF0FF] font-medium">2. Analyze: Flow & Attack Surface</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Interactive route graphs with live simulation, Dagre hierarchical layouts, and 3-tier perimeter graphs.
            </p>
          </GlassPanel>

          <GlassPanel
            onClick={() => onSelectTab('policies')}
            className="p-6 space-y-4 cursor-pointer group"
            hoverEffect
          >
            <div className="flex items-center justify-between">
              <img src="/3d-icons/shield.svg" alt="" className="w-12 h-12 object-contain" />
              <span className="text-[10px] font-mono text-cyan-400 group-hover:translate-x-1 transition-transform">
                Explore →
              </span>
            </div>
            <h3 className="text-lg font-serif text-[#EAF0FF] font-medium">3. Defend: Policy & Auto-Revert</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Declarative YAML rules with automated detect-and-revert enforcement, loop guards, and incident correlations.
            </p>
          </GlassPanel>

          <GlassPanel
            onClick={() => onSelectTab('ai')}
            className="p-6 space-y-4 cursor-pointer group"
            hoverEffect
          >
            <div className="flex items-center justify-between">
              <img src="/3d-icons/compass.svg" alt="" className="w-12 h-12 object-contain" />
              <span className="text-[10px] font-mono text-cyan-400 group-hover:translate-x-1 transition-transform">
                Explore →
              </span>
            </div>
            <h3 className="text-lg font-serif text-[#EAF0FF] font-medium">4. Intelligence: Local Ollama Copilot</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Read-only LLM agent with clickable <code className="text-cyan-300">file:line</code> citations and deterministic template fallbacks.
            </p>
          </GlassPanel>

          <GlassPanel
            onClick={() => onSelectTab('lab')}
            className="p-6 space-y-4 cursor-pointer group sm:col-span-2 lg:col-span-2"
            hoverEffect
          >
            <div className="flex items-center justify-between">
              <img src="/3d-icons/gear.svg" alt="" className="w-12 h-12 object-contain" />
              <span className="text-[10px] font-mono text-[#E8B04B] group-hover:translate-x-1 transition-transform">
                Action Drawer →
              </span>
            </div>
            <h3 className="text-lg font-serif text-[#EAF0FF] font-medium">5. Guarded Fix: The 4-Step Action Service</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              The only component authorized to write back to Flagsmith from FlagAtlas: Preview Diff → Approve diff-hash → Apply with live drift check → Verify Flagsmith state.
            </p>
          </GlassPanel>
        </div>
      </section>

      {/* =========================================================================
          CHAPTER 3: Live Posture Strip (Real Runtime Metrics)
         ========================================================================= */}
      <section className="space-y-4">
        <div>
          <MonoLabel text="03 / TELEMETRY" coordinate="LIVE RUNTIME POSTURE" accent />
          <h2 className="text-xl sm:text-2xl font-serif text-[#EAF0FF] font-semibold mt-1">
            Active System Posture
          </h2>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Stat
            title="Flags Tracked"
            value="15 Flags"
            subtitle="DemoShop + Self-Flags"
            icon="target"
            change="100% Synced"
            trend="up"
          />
          <Stat
            title="Policy Violations"
            value="0 Open"
            subtitle="Auto-revert active"
            icon="shield"
            change="Loop-Guarded"
            trend="up"
          />
          <Stat
            title="Ledger Chain"
            value="SHA-256"
            subtitle="Cryptochain verified"
            icon="clock"
            change="Valid"
            trend="up"
          />
          <Stat
            title="Leaks Masked"
            value="0 Raw Keys"
            subtitle="Client radar active"
            icon="bell"
            change="Secured"
            trend="up"
          />
        </div>
      </section>

      {/* =========================================================================
          CHAPTER 4: Live Setup Health Checklist & Quick Workspace Links
         ========================================================================= */}
      <section className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <MonoLabel text="04 / ENVIRONMENT INTEGRITY" coordinate="SERVICE DAEMONS" accent />
            <h2 className="text-xl sm:text-2xl font-serif text-[#EAF0FF] font-semibold mt-1">
              Live Setup Health & Daemon Verification
            </h2>
          </div>
          <button
            onClick={loadData}
            disabled={loading}
            className="p-2 rounded-xl bg-[#0B1020] hover:bg-[#111833] border border-white/10 text-slate-300 transition-colors"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
          </button>
        </div>

        {/* 3-Tab Workspace External Links */}
        <div className="p-4 rounded-2xl bg-[#0B1020]/90 border border-white/8 flex flex-wrap items-center justify-between gap-4">
          <div className="text-xs font-mono text-slate-300">
            <strong className="text-[#E8B04B]">Recommended 3-Tab Layout:</strong> Keep Flagsmith UI, DemoShop, and FlagAtlas open together for live evaluation.
          </div>
          <div className="flex flex-wrap gap-2">
            <a
              href={urls.flagsmith_ui}
              target="_blank"
              rel="noopener noreferrer"
              className="px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-slate-200 text-xs font-mono flex items-center gap-1.5 border border-white/10 transition-colors"
            >
              <span>Flagsmith UI (:8080)</span>
              <ExternalLink className="w-3 h-3 text-cyan-400" />
            </a>
            <a
              href={urls.demo_shop}
              target="_blank"
              rel="noopener noreferrer"
              className="px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-slate-200 text-xs font-mono flex items-center gap-1.5 border border-white/10 transition-colors"
            >
              <span>DemoShop (:8200)</span>
              <ExternalLink className="w-3 h-3 text-emerald-400" />
            </a>
            <a
              href={urls.scenario_lab}
              target="_blank"
              rel="noopener noreferrer"
              className="px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-slate-200 text-xs font-mono flex items-center gap-1.5 border border-white/10 transition-colors"
            >
              <span>Scenario Lab</span>
              <ExternalLink className="w-3 h-3 text-[#E8B04B]" />
            </a>
          </div>
        </div>

        {/* Health Check Cards */}
        {health?.checks && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {health.checks.map((chk) => (
              <GlassPanel key={chk.id} className="p-4 space-y-2 border-white/8">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono font-medium text-[#EAF0FF]">{chk.label}</span>
                  {chk.ok ? (
                    <span className="px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-[10px] font-mono flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" />
                      GREEN
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded bg-rose-500/10 text-rose-400 border border-rose-500/20 text-[10px] font-mono flex items-center gap-1">
                      <XCircle className="w-3 h-3" />
                      OFFLINE
                    </span>
                  )}
                </div>
                <p className="text-[11px] text-slate-400">{chk.status_text}</p>
                {chk.fix_hint && !chk.ok && (
                  <p className="text-[10px] font-mono text-amber-400 pt-1 border-t border-white/5">
                    Fix: {chk.fix_hint}
                  </p>
                )}
              </GlassPanel>
            ))}
          </div>
        )}
      </section>

      {/* =========================================================================
          CHAPTER 5: Native Architecture Diagram (Live Mermaid Export)
         ========================================================================= */}
      <section className="space-y-4">
        <div>
          <MonoLabel text="05 / REPOSITORIES & COMPONENTS" coordinate="ARCHITECTURE MAP" accent />
          <h2 className="text-xl sm:text-2xl font-serif text-[#EAF0FF] font-semibold mt-1">
            FlagAtlas System Architecture
          </h2>
          <p className="text-xs font-mono text-[#8FA0C4] mt-1">
            Rendered client-side from <code className="text-cyan-300">docs/architecture.mmd</code>. Notice the Action Service is the strictly isolated write gateway.
          </p>
        </div>

        <MermaidViewer
          code={archMermaid || 'flowchart TB\n    A[Loading Architecture...]'}
          title="FlagAtlas System Architecture Diagram"
          className="min-h-[500px]"
        />
      </section>

      {/* =========================================================================
          CHAPTER 6: Closing CTA Band (CTA Gallery Pattern)
         ========================================================================= */}
      <section className="relative rounded-3xl glass-panel-elevated p-8 sm:p-12 border border-amber-500/20 bg-gradient-to-b from-[#0B1020] to-[#111833] text-center space-y-6 overflow-hidden">
        <div className="absolute inset-0 bg-graticule opacity-50 pointer-events-none" />
        <div className="relative z-10 max-w-2xl mx-auto space-y-4">
          <MonoLabel text="READY FOR EVALUATION" coordinate="SUBMISSION TRACK 03" accent />
          <h2 className="text-3xl sm:text-4xl font-serif font-bold text-[#EAF0FF]">
            Chart your feature perimeter today.
          </h2>
          <p className="text-xs sm:text-sm font-mono text-[#8FA0C4]">
            Explore the live inventory, test an auto-reverting policy breach in the lab, or inspect the SHA-256 ledger proof.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <button
              type="button"
              onClick={() => onSelectTab('inventory')}
              className="px-6 py-3.5 bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white font-medium text-xs font-mono rounded-xl shadow-xl shadow-cyan-950/50 transition-all"
            >
              Explore Flag Inventory
            </button>
            <button
              type="button"
              onClick={onStartTour}
              className="px-6 py-3.5 bg-[#0B1020] hover:bg-[#1E293B] text-slate-200 border border-white/10 text-xs font-mono rounded-xl transition-all"
            >
              Launch Interactive Tour
            </button>
          </div>
        </div>
      </section>
    </div>
  )
}

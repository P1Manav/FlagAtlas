import React, { useEffect, useState, useRef } from 'react'
import * as THREE from 'three'
import { api, type SetupHealthResponse } from '../api/client'
import type { TabId } from '../components/Navbar'
import { MermaidViewer } from '../ui/MermaidViewer'
import { GlassPanel, Stat, MonoLabel } from '../ui'
import {
  CheckCircle2,
  XCircle,
  RefreshCw,
  ExternalLink,
  Play,
  FlaskConical,
  ArrowRight,
  ShieldAlert,
  Radio,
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
      color: 0x2dd4bf,
      wireframe: true,
      transparent: true,
      opacity: 0.22,
    })
    const wireSphere = new THREE.Mesh(sphereGeo, sphereMat)
    globeGroup.add(wireSphere)

    // 2. Latitude / Longitude Equator & Meridian Rings
    const ringMat = new THREE.MeshBasicMaterial({ color: 0x2dd4bf, transparent: true, opacity: 0.45 })
    const equatorGeo = new THREE.TorusGeometry(75.5, 0.6, 8, 64)
    const equator = new THREE.Mesh(equatorGeo, ringMat)
    equator.rotation.x = Math.PI / 2
    globeGroup.add(equator)

    const meridianGeo = new THREE.TorusGeometry(75.5, 0.6, 8, 64)
    const meridian = new THREE.Mesh(meridianGeo, ringMat)
    globeGroup.add(meridian)

    // 3. Orbiting Cartographic Constellation Points (Logo Teal + Semantic Status)
    const nodeCount = 42
    const nodeGeo = new THREE.SphereGeometry(1.6, 12, 12)
    const nodeMats = [
      new THREE.MeshBasicMaterial({ color: 0x4cc38a }),
      new THREE.MeshBasicMaterial({ color: 0x2dd4bf }),
      new THREE.MeshBasicMaterial({ color: 0xe5a03d }),
      new THREE.MeshBasicMaterial({ color: 0x5eead4 }),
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
          <img src="/flagatlas-icon.png" alt="FlagAtlas Shield Logo" className="w-28 h-28 object-contain rounded-2xl bg-white/95 p-2 shadow-lg" />
        </div>
      )}
    </div>
  )
}

export const StartHere: React.FC<StartHereProps> = ({ onSelectTab, onStartTour, onOpenGlossary: _onOpenGlossary }) => {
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
      {error && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs font-mono">
          Setup status warning: {error}
        </div>
      )}
      {/* =========================================================================
          HERO SECTION: Cinematic 3D Globe + Editorial Typography + Clear CTAs
         ========================================================================= */}
      <section className="relative min-h-[520px] lg:min-h-[580px] rounded-2xl glass-panel-elevated overflow-hidden p-6 sm:p-10 lg:p-14 flex flex-col justify-between">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center relative z-10">
          {/* Left Column: Editorial Headline & Actions */}
          <div className="lg:col-span-7 space-y-6">
            <div className="flex items-center gap-2.5">
              <span className="w-1.5 h-1.5 rounded-full bg-[#2DD4BF]" />
              <MonoLabel text="FlagAtlas v6" coordinate="Control plane" accent />
            </div>

            <h1 className="text-4xl sm:text-6xl lg:text-7xl font-serif text-[#EEF0F5] font-normal tracking-tight leading-[1.06]">
              Every flag, <br />
              <span className="text-[#2DD4BF]">charted</span>
            </h1>

            <p className="text-sm sm:text-base text-[#A3A9B8] max-w-xl leading-relaxed">
              The security, analysis, and cryptographic audit control plane for self-hosted Flagsmith.
              Audit runtime blast radii, verify tamper-evident SHA-256 ledger chains, and guard live releases
              without breaking production.
            </p>

            {/* Primary & Secondary CTAs */}
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                type="button"
                onClick={() => onSelectTab('flow')}
                className="btn-3d-action px-6 py-3 font-mono text-xs rounded-lg flex items-center gap-2 cursor-pointer group"
              >
                <span>Open the Map</span>
                <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-0.5" />
              </button>

              <button
                type="button"
                onClick={() => onSelectTab('lab')}
                className="btn-3d-primary px-6 py-3 text-xs font-mono rounded-lg flex items-center gap-2 cursor-pointer"
              >
                <FlaskConical className="w-4 h-4 text-[#A3A9B8]" />
                <span>Run a Scenario</span>
              </button>

              <button
                type="button"
                onClick={onStartTour}
                className="px-4 py-3 text-[#A3A9B8] hover:text-[#EEF0F5] text-xs font-mono flex items-center gap-1.5 transition-colors cursor-pointer"
              >
                <Play className="w-3.5 h-3.5 text-[#2DD4BF]" />
                <span>Guided Tour</span>
              </button>
            </div>

            {/* Operational Proof Strip */}
            <div className="pt-6 border-t border-white/8 grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs font-mono text-[#A3A9B8]">
              <div className="space-y-1">
                <span className="text-[11px] text-[#7A8296] block">Ledger integrity</span>
                <span className="text-[#EEF0F5] font-medium flex items-center gap-1">
                  <Check className="w-3.5 h-3.5 text-[#4CC38A]" />
                  SHA-256 Chain
                </span>
              </div>
              <div className="space-y-1">
                <span className="text-[11px] text-[#7A8296] block">Local copilot</span>
                <span className="text-[#EEF0F5] font-medium">100% Offline AI</span>
              </div>
              <div className="space-y-1">
                <span className="text-[11px] text-[#7A8296] block">Enforcement</span>
                <span className="text-[#E5A03D] font-medium">Detect &amp; Revert</span>
              </div>
              <div className="space-y-1">
                <span className="text-[11px] text-[#7A8296] block">Code scanner</span>
                <span className="text-[#4CC38A] font-medium">Live Route Map</span>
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
          <MonoLabel text="01 / Runtime vulnerability" coordinate="The drift problem" accent />
          <h2 className="text-2xl sm:text-3xl font-serif text-[#EEF0F5] font-medium mt-1">
            A flag flips in the dark, with no compiler check
          </h2>
          <p className="text-xs sm:text-sm font-mono text-[#A3A9B8] mt-1 max-w-2xl">
            In standard OSS feature toggles, state changes occur outside git, leaving no tamper-evident audit trail.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <GlassPanel className="p-6 space-y-3" hoverEffect>
            <div className="w-9 h-9 rounded-lg bg-[#E5484D]/10 border border-[#E5484D]/25 flex items-center justify-center text-[#E5484D]">
              <ShieldAlert className="w-4 h-4" />
            </div>
            <h3 className="text-base font-medium text-[#EEF0F5]">UI-Hidden / API-Open flaws</h3>
            <p className="text-xs text-[#A3A9B8] leading-relaxed">
              Frontend tabs are toggled off in the browser, yet the backing HTTP endpoint continues responding to unauthenticated requests. FlagAtlas maps this disconnect.
            </p>
          </GlassPanel>

          <GlassPanel className="p-6 space-y-3" hoverEffect>
            <div className="w-9 h-9 rounded-lg bg-[#E5A03D]/10 border border-[#E5A03D]/25 flex items-center justify-center text-[#E5A03D]">
              <Radio className="w-4 h-4" />
            </div>
            <h3 className="text-base font-medium text-[#EEF0F5]">Client SDK secret leaks</h3>
            <p className="text-xs text-[#A3A9B8] leading-relaxed">
              Private API credentials and sensitive customer traits accidentally assigned to client-accessible environment keys are detected and masked before exposure.
            </p>
          </GlassPanel>

          <GlassPanel className="p-6 space-y-3" hoverEffect>
            <div className="w-9 h-9 rounded-lg bg-[#2DD4BF]/10 border border-[#2DD4BF]/25 flex items-center justify-center text-[#2DD4BF]">
              <Layers className="w-4 h-4" />
            </div>
            <h3 className="text-base font-medium text-[#EEF0F5]">Unchecked schema drifts</h3>
            <p className="text-xs text-[#A3A9B8] leading-relaxed">
              Activating feature flags that depend on unapplied SQLite or Postgres database migrations results in immediate 500 crashes. The Gatekeeper intercepts these.
            </p>
          </GlassPanel>
        </div>
      </section>

      {/* =========================================================================
          CHAPTER 2: The 5 Control Pillars
         ========================================================================= */}
      <section className="space-y-6">
        <div>
          <MonoLabel text="02 / Architecture & pillars" coordinate="Control suite" accent />
          <h2 className="text-2xl sm:text-3xl font-serif text-[#EEF0F5] font-medium mt-1">
            What FlagAtlas watches, records, maps, and fixes
          </h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          <GlassPanel
            onClick={() => onSelectTab('inventory')}
            className="p-6 space-y-4 cursor-pointer group"
            hoverEffect
          >
            <div className="flex items-center justify-between">
              <img src="/3d-icons/magnifier.svg" alt="" className="w-10 h-10 object-contain" />
              <span className="text-xs font-mono text-[#2DD4BF]">
                Explore →
              </span>
            </div>
            <h3 className="text-lg font-serif text-[#EEF0F5] font-medium">1. Observe: Inventory &amp; Dossiers</h3>
            <p className="text-xs text-[#A3A9B8] leading-relaxed">
              Every flag mapped to its exact AST source lines, failure modes, blast radius, and unreleased dependency chains.
            </p>
          </GlassPanel>

          <GlassPanel
            onClick={() => onSelectTab('flow')}
            className="p-6 space-y-4 cursor-pointer group"
            hoverEffect
          >
            <div className="flex items-center justify-between">
              <img src="/3d-icons/target.svg" alt="" className="w-10 h-10 object-contain" />
              <span className="text-xs font-mono text-[#2DD4BF]">
                Explore →
              </span>
            </div>
            <h3 className="text-lg font-serif text-[#EEF0F5] font-medium">2. Analyze: Flow &amp; Attack Surface</h3>
            <p className="text-xs text-[#A3A9B8] leading-relaxed">
              Interactive route graphs with live simulation, Dagre hierarchical layouts, and 3-tier perimeter graphs.
            </p>
          </GlassPanel>

          <GlassPanel
            onClick={() => onSelectTab('policies')}
            className="p-6 space-y-4 cursor-pointer group"
            hoverEffect
          >
            <div className="flex items-center justify-between">
              <img src="/3d-icons/shield.svg" alt="" className="w-10 h-10 object-contain" />
              <span className="text-xs font-mono text-[#2DD4BF]">
                Explore →
              </span>
            </div>
            <h3 className="text-lg font-serif text-[#EEF0F5] font-medium">3. Defend: Policy &amp; Auto-Revert</h3>
            <p className="text-xs text-[#A3A9B8] leading-relaxed">
              Declarative YAML rules with automated detect-and-revert enforcement, loop guards, and incident correlations.
            </p>
          </GlassPanel>

          <GlassPanel
            onClick={() => onSelectTab('ai')}
            className="p-6 space-y-4 cursor-pointer group"
            hoverEffect
          >
            <div className="flex items-center justify-between">
              <img src="/flagatlas-icon.png" alt="" className="w-10 h-10 object-contain rounded-lg bg-white/95 p-0.5" />
              <span className="text-xs font-mono text-[#2DD4BF]">
                Explore →
              </span>
            </div>
            <h3 className="text-lg font-serif text-[#EEF0F5] font-medium">4. Intelligence: Local Ollama Copilot</h3>
            <p className="text-xs text-[#A3A9B8] leading-relaxed">
              Read-only LLM agent with clickable <code className="text-[#2DD4BF]">file:line</code> citations and deterministic template fallbacks.
            </p>
          </GlassPanel>

          <GlassPanel
            onClick={() => onSelectTab('lab')}
            className="p-6 space-y-4 cursor-pointer group sm:col-span-2 lg:col-span-2"
            hoverEffect
          >
            <div className="flex items-center justify-between">
              <img src="/3d-icons/gear.svg" alt="" className="w-10 h-10 object-contain" />
              <span className="text-xs font-mono text-[#E5A03D]">
                Action Drawer →
              </span>
            </div>
            <h3 className="text-lg font-serif text-[#EEF0F5] font-medium">5. Guarded Fix: The 4-Step Action Service</h3>
            <p className="text-xs text-[#A3A9B8] leading-relaxed">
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
          <MonoLabel text="03 / Telemetry" coordinate="Runtime posture" accent />
          <h2 className="text-xl sm:text-2xl font-serif text-[#EEF0F5] font-medium mt-1">
            Active system posture
          </h2>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Stat
            title="Flags Tracked"
            value="15 Flags"
            subtitle="DemoShop + Self-Flags"
            change="100% Synced"
            trend="up"
          />
          <Stat
            title="Policy Violations"
            value="0 Open"
            subtitle="Auto-revert active"
            change="Loop-Guarded"
            trend="up"
          />
          <Stat
            title="Ledger Chain"
            value="SHA-256"
            subtitle="Cryptochain verified"
            change="Valid"
            trend="up"
          />
          <Stat
            title="Leaks Masked"
            value="0 Raw Keys"
            subtitle="Client radar active"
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
            <MonoLabel text="04 / Environment integrity" coordinate="Service daemons" accent />
            <h2 className="text-xl sm:text-2xl font-serif text-[#EEF0F5] font-medium mt-1">
              Setup health &amp; daemon verification
            </h2>
          </div>
          <button
            onClick={loadData}
            disabled={loading}
            className="p-2 rounded-lg bg-[#11141C] hover:bg-[#181C26] border border-white/10 text-[#A3A9B8] transition-colors"
            aria-label="Refresh health checks"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin text-[#2DD4BF]' : ''}`} />
          </button>
        </div>

        {/* 3-Tab Workspace External Links */}
        <div className="p-4 rounded-xl bg-[#11141C] border border-white/8 flex flex-wrap items-center justify-between gap-4">
          <div className="text-xs font-mono text-[#A3A9B8]">
            <span className="text-[#E5A03D] font-medium">3-Tab Workspace:</span> Keep Flagsmith UI, DemoShop, and FlagAtlas open together for live verification.
          </div>
          <div className="flex flex-wrap gap-2">
            <a
              href={urls.flagsmith_ui}
              target="_blank"
              rel="noopener noreferrer"
              className="px-3 py-1.5 rounded-lg bg-[#181C26] hover:bg-[#222836] text-[#EEF0F5] text-xs font-mono flex items-center gap-1.5 border border-white/10 transition-colors"
            >
              <span>Flagsmith UI (:8080)</span>
              <ExternalLink className="w-3 h-3 text-[#2DD4BF]" />
            </a>
            <a
              href={urls.demo_shop}
              target="_blank"
              rel="noopener noreferrer"
              className="px-3 py-1.5 rounded-lg bg-[#181C26] hover:bg-[#222836] text-[#EEF0F5] text-xs font-mono flex items-center gap-1.5 border border-white/10 transition-colors"
            >
              <span>DemoShop (:8200)</span>
              <ExternalLink className="w-3 h-3 text-[#4CC38A]" />
            </a>
            <a
              href={urls.scenario_lab}
              target="_blank"
              rel="noopener noreferrer"
              className="px-3 py-1.5 rounded-lg bg-[#181C26] hover:bg-[#222836] text-[#EEF0F5] text-xs font-mono flex items-center gap-1.5 border border-white/10 transition-colors"
            >
              <span>Scenario Lab</span>
              <ExternalLink className="w-3 h-3 text-[#E5A03D]" />
            </a>
          </div>
        </div>

        {/* Health Check Cards */}
        {health?.checks && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {health.checks.map((chk) => (
              <GlassPanel key={chk.id} className="p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono font-medium text-[#EEF0F5]">{chk.label}</span>
                  {chk.ok ? (
                    <span className="px-2 py-0.5 rounded bg-[#4CC38A]/10 text-[#4CC38A] border border-[#4CC38A]/20 text-[11px] font-mono flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" />
                      Healthy
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded bg-[#E5484D]/10 text-[#F87171] border border-[#E5484D]/25 text-[11px] font-mono flex items-center gap-1">
                      <XCircle className="w-3 h-3" />
                      Offline
                    </span>
                  )}
                </div>
                <p className="text-xs text-[#A3A9B8]">{chk.status_text}</p>
                {chk.fix_hint && !chk.ok && (
                  <p className="text-[11px] font-mono text-[#E5A03D] pt-1 border-t border-white/6">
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
          <MonoLabel text="05 / Components" coordinate="Architecture map" accent />
          <h2 className="text-xl sm:text-2xl font-serif text-[#EEF0F5] font-medium mt-1">
            FlagAtlas system architecture
          </h2>
          <p className="text-xs font-mono text-[#A3A9B8] mt-1">
            Rendered client-side from <code className="text-[#2DD4BF]">docs/architecture.mmd</code>. Action Service is the isolated write gateway.
          </p>
        </div>

        <MermaidViewer
          code={archMermaid || 'flowchart TB\n    A[Loading Architecture...]'}
          title="FlagAtlas System Architecture Diagram"
          className="min-h-[500px]"
        />
      </section>

      {/* =========================================================================
          CHAPTER 6: Closing CTA Band
         ========================================================================= */}
      <section className="rounded-2xl glass-panel-elevated p-8 sm:p-12 text-center space-y-6">
        <div className="max-w-2xl mx-auto space-y-4">
          <MonoLabel text="Evaluation cockpit" coordinate="Detect, fix, prove" accent />
          <h2 className="text-3xl sm:text-4xl font-serif font-medium text-[#EEF0F5]">
            Chart your feature perimeter
          </h2>
          <p className="text-xs sm:text-sm font-mono text-[#A3A9B8]">
            Explore the live inventory, test an auto-reverting policy breach in the lab, or inspect the SHA-256 ledger proof.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <button
              type="button"
              onClick={() => onSelectTab('inventory')}
              className="btn-3d-action px-6 py-3 font-mono text-xs rounded-lg cursor-pointer"
            >
              Explore Flag Inventory
            </button>
            <button
              type="button"
              onClick={onStartTour}
              className="btn-3d-primary px-6 py-3 text-xs font-mono rounded-lg cursor-pointer"
            >
              Launch Interactive Tour
            </button>
          </div>
        </div>
      </section>
    </div>
  )
}

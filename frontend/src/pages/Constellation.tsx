import React, { Suspense, useEffect, useState, useRef, useCallback } from 'react'
import ForceGraph2D from 'react-force-graph-2d'
import * as THREE from 'three'
import SpriteText from 'three-spritetext'
import { api } from '../api/client'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { MermaidViewer } from '../ui/MermaidViewer'
import { GlassPanel, Segmented, MonoLabel, SidePanel, RiskBadge } from '../ui'
import {
  Globe2,
  RefreshCw,
  Box,
  Square,
  Layers,
  Maximize2,
  RotateCcw,
  Pin,
  Network,
} from 'lucide-react'

const ForceGraph3D = React.lazy(() => import('react-force-graph-3d'))

function hasWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas')
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext('webgl2') || canvas.getContext('webgl') || canvas.getContext('experimental-webgl'))
    )
  } catch {
    return false
  }
}

interface ConstellationProps {
  onSelectFlag: (flagName: string) => void
}

export const Constellation: React.FC<ConstellationProps> = ({ onSelectFlag }) => {
  const [data, setData] = useState<{ nodes: any[]; links: any[] }>({ nodes: [], links: [] })
  const [loading, setLoading] = useState(true)
  const [mode, setMode] = useState<'3d' | '2d' | 'clusters'>('3d')
  const [webglAvailable] = useState<boolean>(() => hasWebGL())
  const [selectedNode, setSelectedNode] = useState<any | null>(null)
  const [hasStickyNodes, setHasStickyNodes] = useState(false)
  const [clusterSubMode, setClusterSubMode] = useState<'map' | 'mermaid'>('map')

  // Mermaid Cluster Data
  const [mermaidData, setMermaidData] = useState<{
    mermaid: string
    meta: any
    node_index: Record<string, any>
  } | null>(null)

  const fg2dRef = useRef<any>(null)
  const fg3dRef = useRef<any>(null)

  // Auto-center and zoom camera whenever user changes viewing modes
  useEffect(() => {
    if (mode === '2d' && fg2dRef.current) {
      const timer = setTimeout(() => {
        fg2dRef.current?.zoomToFit(500, 60)
      }, 150)
      return () => clearTimeout(timer)
    } else if (mode === '3d' && fg3dRef.current) {
      const timer = setTimeout(() => {
        fg3dRef.current?.zoomToFit(500, 60)
      }, 150)
      return () => clearTimeout(timer)
    }
  }, [mode, clusterSubMode])

  const loadGraph = async () => {
    setLoading(true)
    try {
      const [res, mmd] = await Promise.all([
        api.getConstellation(),
        api.getConstellationMermaid(),
      ])

      const formattedNodes = (res.nodes || []).map((n: any) => {
        const score = Number(n.risk_score || 0)
        let color = '#22C55E' // Low risk emerald
        let level = 'low'
        if (score >= 70) {
          color = '#EF4444' // Critical red
          level = 'critical'
        } else if (score >= 40) {
          color = '#CA6D3C' // High orange-coral
          level = 'high'
        } else if (score >= 20) {
          color = '#FFB686' // Medium warm amber
          level = 'medium'
        }

        const isOwnerless = Boolean(n.is_ownerless || (n.owners || []).length === 0)
        const size = Math.max(6, Math.min(18, (score / 100) * 14 + 6))

        return {
          ...n,
          id: n.id || n.name,
          name: n.name || n.id,
          risk_score: score,
          risk_level: level,
          risk_color: color,
          color,
          size,
          val: size * 2,
          ownerless: isOwnerless,
        }
      })

      const formattedLinks = (res.links || []).map((l: any) => ({
        ...l,
        source: typeof l.source === 'object' ? l.source.id : l.source,
        target: typeof l.target === 'object' ? l.target.id : l.target,
        color: l.type === 'dependency' ? 'rgba(204, 255, 255, 0.55)' : 'rgba(245, 158, 11, 0.45)',
      }))

      setData({ nodes: formattedNodes, links: formattedLinks })
      setMermaidData(mmd)
      setHasStickyNodes(false)
      setTimeout(() => {
        if (fg2dRef.current) fg2dRef.current.zoomToFit(500, 60)
        if (fg3dRef.current) fg3dRef.current.zoomToFit(500, 60)
      }, 350)
    } catch (err: any) {
      console.error('Failed to load constellation:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadGraph()
  }, [])

  // Setup 3D Scene: Starfield, lighting, camera controls
  const handleEngineInit = useCallback(() => {
    if (!fg3dRef.current) return
    const scene = fg3dRef.current.scene()
    if (!scene) return

    // Add starfield
    const starCount = 800
    const starGeo = new THREE.BufferGeometry()
    const starCoords = new Float32Array(starCount * 3)
    for (let i = 0; i < starCount * 3; i++) {
      starCoords[i] = (Math.random() - 0.5) * 1800
    }
    starGeo.setAttribute('position', new THREE.BufferAttribute(starCoords, 3))
    const starMat = new THREE.PointsMaterial({
      color: 0xccffff,
      size: 2.2,
      transparent: true,
      opacity: 0.55,
    })
    const starField = new THREE.Points(starGeo, starMat)
    scene.add(starField)

    // Ambient and focal directional lights
    const ambient = new THREE.AmbientLight(0xffffff, 0.85)
    scene.add(ambient)
    const p1 = new THREE.PointLight(0xccffff, 3.0, 1400)
    p1.position.set(200, 300, 200)
    scene.add(p1)

    // Auto rotate controls
    const controls = fg3dRef.current.controls()
    if (controls) {
      controls.autoRotate = true
      controls.autoRotateSpeed = 0.35
    }

    // Fit camera
    setTimeout(() => {
      if (fg3dRef.current) {
        fg3dRef.current.zoomToFit(600, 60)
      }
    }, 400)
  }, [])

  // Custom 3D Node Object with emissive sphere, ownerless torus, and text sprite
  const nodeThreeObject = useCallback((node: any) => {
    const group = new THREE.Group()
    const size = node.size || 8

    // 1. Emissive core sphere
    const sphereGeo = new THREE.SphereGeometry(size, 20, 20)
    const sphereMat = new THREE.MeshStandardMaterial({
      color: node.color,
      emissive: node.color,
      emissiveIntensity: 0.7,
      roughness: 0.25,
      metalness: 0.75,
    })
    const sphere = new THREE.Mesh(sphereGeo, sphereMat)
    group.add(sphere)

    // 2. Ownerless Planetary Torus Ring (using #CCFFFF)
    if (node.ownerless) {
      const ringGeo = new THREE.TorusGeometry(size * 1.7, 0.7, 8, 28)
      const ringMat = new THREE.MeshStandardMaterial({
        color: 0xccffff,
        emissive: 0x00e5ff,
        emissiveIntensity: 0.6,
      })
      const ring = new THREE.Mesh(ringGeo, ringMat)
      ring.rotation.x = Math.PI / 2.3
      group.add(ring)
    }

    // 3. Text label sprite via three-spritetext
    const sprite = new SpriteText(node.name)
    sprite.color = '#F8FAFC'
    sprite.textHeight = Math.max(3.5, size * 0.55)
    sprite.fontFace = 'monospace'
    sprite.backgroundColor = 'rgba(31, 4, 77, 0.9)'
    sprite.padding = 1.5
    sprite.borderRadius = 3
    sprite.position.y = size + 5
    group.add(sprite)

    return group
  }, [])

  // Handle click in 3D: fly camera to node and select
  const handle3DNodeClick = useCallback(
    (node: any) => {
      setSelectedNode(node)
      if (fg3dRef.current) {
        const distance = 80
        const distRatio = 1 + distance / Math.hypot(node.x, node.y, node.z)
        fg3dRef.current.cameraPosition(
          { x: node.x * distRatio, y: node.y * distRatio, z: node.z * distRatio },
          node,
          1000
        )
      }
    },
    []
  )

  // Sticky node drag handlers for 3D: permanently fixes node at dragged location
  const handle3DNodeDrag = useCallback((node: any) => {
    node.fx = node.x
    node.fy = node.y
    node.fz = node.z
    setHasStickyNodes(true)
    const controls = fg3dRef.current?.controls()
    if (controls) {
      controls.autoRotate = false
    }
  }, [])

  const handle3DNodeDragEnd = useCallback((node: any) => {
    node.fx = node.x
    node.fy = node.y
    node.fz = node.z
    setHasStickyNodes(true)
  }, [])

  // Sticky node drag handlers for 2D: permanently fixes node at dragged location
  const handle2DNodeDrag = useCallback((node: any) => {
    node.fx = node.x
    node.fy = node.y
    setHasStickyNodes(true)
  }, [])

  const handle2DNodeDragEnd = useCallback((node: any) => {
    node.fx = node.x
    node.fy = node.y
    setHasStickyNodes(true)
  }, [])

  // Unpin all nodes back to natural force-directed equilibrium
  const handleResetNodePositions = () => {
    data.nodes.forEach((n: any) => {
      n.fx = undefined
      n.fy = undefined
      n.fz = undefined
    })
    setHasStickyNodes(false)
    if (fg3dRef.current?.d3ReheatSimulation) {
      fg3dRef.current.d3ReheatSimulation()
    }
    if (fg2dRef.current?.d3ReheatSimulation) {
      fg2dRef.current.d3ReheatSimulation()
    }
  }

  const handleResetCamera = () => {
    if (mode === '3d' && fg3dRef.current) {
      fg3dRef.current.zoomToFit(500, 50)
      const controls = fg3dRef.current.controls()
      if (controls) {
        controls.autoRotate = true
      }
    } else if (mode === '2d' && fg2dRef.current) {
      fg2dRef.current.zoomToFit(500, 50)
    }
  }

  return (
    <div className="space-y-4 flex flex-col min-h-[calc(100vh-10rem)]">
      {/* Header and Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="CELESTIAL MAP" coordinate="CONST-003 / 3D-GL" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#F0F6FF] flex items-center space-x-2.5 mt-1">
            <Globe2 className="w-7 h-7 text-[#CCFFFF]" />
            <span>Constellation Map</span>
          </h1>
          <p className="text-xs font-mono text-[#8FA0C4] mt-1">
            Living force-directed constellation of feature flags, shared AST modules, and policy constraints in WebGL space.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Mode Switcher */}
          <Segmented
            options={[
              { id: '3d', label: '3D Constellation', icon: <Box className="w-3.5 h-3.5 text-[#CCFFFF]" /> },
              { id: '2d', label: '2D Starfield', icon: <Square className="w-3.5 h-3.5 text-[#CCFFFF]" /> },
              { id: 'clusters', label: 'Cluster Overview', icon: <Layers className="w-3.5 h-3.5 text-[#FFB686]" /> },
            ]}
            value={mode}
            onChange={(m) => {
              if (m === '3d' && !webglAvailable) return
              setMode(m)
            }}
          />

          {/* Reset Sticky Node Positions Button */}
          {hasStickyNodes && (
            <button
              type="button"
              onClick={handleResetNodePositions}
              title="Reset sticky dragged positions back to simulation equilibrium"
              className="px-2.5 py-1.5 rounded-xl bg-[#1F044D] hover:bg-[#2E0973] border border-[#FFB686]/30 text-[#FFB686] text-xs font-mono flex items-center gap-1.5 transition-all shadow-sm"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Reset Positions</span>
            </button>
          )}

          <button
            type="button"
            onClick={handleResetCamera}
            title="Reset Camera & Center Constellation"
            className="p-2 rounded-xl bg-[#1F044D] hover:bg-[#2E0973] border border-[#CCFFFF]/20 text-slate-300 transition-colors"
          >
            <Maximize2 className="w-4 h-4 text-[#CCFFFF]" />
          </button>

          <PageHelpButton tabId="constellation" />

          <button
            onClick={loadGraph}
            className="px-3 py-1.5 bg-[#1F044D] hover:bg-[#2E0973] border border-[#CCFFFF]/20 text-slate-200 text-xs font-mono rounded-xl flex items-center space-x-1.5 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-[#CCFFFF]' : ''}`} />
            <span>Sync</span>
          </button>
        </div>
      </div>

      {/* Fallback Notice if WebGL is unavailable */}
      {!webglAvailable && (
        <div className="p-3 bg-amber-500/10 border border-amber-500/20 rounded-xl text-[#FFB686] text-xs font-mono">
          WebGL acceleration is unavailable in this environment; rendered in crisp 2D vector starfield mode.
        </div>
      )}

      {/* Legend Ribbon */}
      <GlassPanel className="p-3 border-[#CCFFFF]/15 bg-[#130031]/90 flex flex-wrap items-center justify-between gap-4 text-xs font-mono">
        <div className="flex flex-wrap items-center gap-4">
          <span className="text-slate-400 uppercase text-[10px] tracking-wider font-semibold">
            Risk & Hierarchy Legend:
          </span>
          <span className="flex items-center space-x-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(34,197,94,0.6)]" />
            <span className="text-emerald-300">Low Risk</span>
          </span>
          <span className="flex items-center space-x-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-[#FFB686] shadow-[0_0_8px_rgba(255,182,134,0.6)]" />
            <span className="text-[#FFB686]">Medium Risk</span>
          </span>
          <span className="flex items-center space-x-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-[#E49260] shadow-[0_0_8px_rgba(228,146,96,0.6)]" />
            <span className="text-[#E49260]">High Risk</span>
          </span>
          <span className="flex items-center space-x-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-red-400 shadow-[0_0_8px_rgba(239,68,68,0.6)]" />
            <span className="text-red-300">Critical Risk</span>
          </span>
          <span className="flex items-center space-x-1.5">
            <span className="w-3.5 h-3.5 rounded-full border-2 border-[#FFB686] bg-transparent flex items-center justify-center">
              <span className="w-1 h-1 rounded-full bg-[#FFB686]" />
            </span>
            <span className="text-[#FFB686]">Ownerless Flag Ring</span>
          </span>
        </div>

        <div className="text-[10px] text-slate-400 flex items-center gap-2">
          <Pin className="w-3 h-3 text-[#CCFFFF]" />
          <span>Nodes are sticky when dragged</span>
          <span>•</span>
          <span>Click node for dossier</span>
        </div>
      </GlassPanel>

      {/* Main Constellation Canvas */}
      <div className="flex-1 min-h-[680px] flex flex-col">
        {mode === 'clusters' ? (
          <div className="flex-1 min-h-[680px] flex flex-col space-y-2">
            <div className="flex items-center justify-between px-1">
              <span className="text-xs font-mono text-[#CCFFFF] font-semibold flex items-center gap-2">
                <Layers className="w-4 h-4 text-[#FFB686]" />
                <span>Cluster Domain Grouping (Tags & Boundaries)</span>
              </span>
              <Segmented
                options={[
                  { id: 'map', label: 'Cluster Map (Sticky Drag)', icon: <Network className="w-3.5 h-3.5 text-[#CCFFFF]" /> },
                  { id: 'mermaid', label: 'Mermaid Diagram (Editor)', icon: <Layers className="w-3.5 h-3.5 text-[#FFB686]" /> },
                ]}
                value={clusterSubMode}
                onChange={(m) => setClusterSubMode(m as 'map' | 'mermaid')}
              />
            </div>

            {clusterSubMode === 'mermaid' ? (
              <MermaidViewer
                code={mermaidData?.mermaid || 'flowchart TB\n    A[Loading Constellation...]'}
                nodeIndex={mermaidData?.node_index || {}}
                onNodeClick={(_id, node) => {
                  if (node.flag) onSelectFlag(node.flag)
                }}
                title="Cluster Overview (Tags & Domains)"
                className="flex-1 min-h-[680px]"
              />
            ) : (
              <GlassPanel className="relative w-full h-[680px] min-h-[600px] overflow-hidden rounded-2xl border border-[#CCFFFF]/25 bg-[#130031] shadow-2xl">
                <ForceGraph2D
                  ref={fg2dRef}
                  graphData={data}
                  enableNodeDrag={true}
                  onNodeDrag={handle2DNodeDrag}
                  onNodeDragEnd={handle2DNodeDragEnd}
                  onEngineStop={() => fg2dRef.current?.zoomToFit(400, 60)}
                  nodeCanvasObject={(node: any, ctx: CanvasRenderingContext2D, globalScale: number) => {
                    const label = node.name
                    const r = node.size || 8
                    const cluster = node.tags?.[0]?.label || node.cluster || 'Core'

                    // Glowing cluster halo
                    ctx.save()
                    ctx.beginPath()
                    ctx.arc(node.x, node.y, r + 4, 0, 2 * Math.PI, false)
                    ctx.fillStyle = node.color
                    ctx.shadowColor = node.color
                    ctx.shadowBlur = 14
                    ctx.fill()
                    ctx.restore()

                    // Ownerless cyan outer ring
                    if (node.ownerless) {
                      ctx.beginPath()
                      ctx.arc(node.x, node.y, r + 7, 0, 2 * Math.PI, false)
                      ctx.strokeStyle = '#CCFFFF'
                      ctx.lineWidth = 2 / globalScale
                      ctx.stroke()
                    }

                    // Cluster tag pill above node
                    const tagFontSize = Math.max(8, 10 / globalScale)
                    ctx.font = `${tagFontSize}px monospace`
                    ctx.textAlign = 'center'
                    ctx.textBaseline = 'bottom'
                    ctx.fillStyle = '#CCFFFF'
                    ctx.fillText(`[${cluster}]`, node.x, node.y - r - 2)

                    // Crisp flag name label below node
                    const fontSize = Math.max(10, 12 / globalScale)
                    ctx.font = `${fontSize}px monospace`
                    ctx.textAlign = 'center'
                    ctx.textBaseline = 'top'
                    ctx.fillStyle = '#F0F6FF'
                    ctx.fillText(label, node.x, node.y + r + 4)
                  }}
                  onNodeClick={(node: any) => {
                    setSelectedNode(node)
                  }}
                  linkColor={() => 'rgba(204, 255, 255, 0.45)'}
                  linkWidth={1.4}
                  backgroundColor="#130031"
                />

                <div className="absolute top-4 left-4 z-10 pointer-events-none">
                  <span className="px-2.5 py-1 rounded-lg bg-[#1F044D]/90 border border-[#CCFFFF]/30 text-xs font-mono text-[#F0F6FF] shadow-md backdrop-blur-md">
                    Renderer: <strong>Clustered Domain Starfield (Sticky Drag)</strong>
                  </span>
                </div>
              </GlassPanel>
            )}
          </div>
        ) : mode === '3d' && webglAvailable ? (
          <GlassPanel className="relative w-full h-[680px] min-h-[600px] overflow-hidden rounded-2xl border border-[#CCFFFF]/25 bg-[#130031] shadow-2xl">
            <Suspense
              fallback={
                <div className="h-full flex items-center justify-center text-xs text-slate-400 font-mono">
                  Synthesizing 3D Constellation Space...
                </div>
              }
            >
              <ForceGraph3D
                ref={fg3dRef}
                graphData={data}
                nodeThreeObject={nodeThreeObject}
                nodeLabel={(n: any) => `${n.name} (Risk: ${n.risk_score})`}
                onNodeClick={handle3DNodeClick}
                enableNodeDrag={true}
                onNodeDrag={handle3DNodeDrag}
                onNodeDragEnd={handle3DNodeDragEnd}
                onEngineStop={handleEngineInit}
                linkColor={(l: any) => l.color || 'rgba(204, 255, 255, 0.45)'}
                linkWidth={1.2}
                linkOpacity={0.4}
                backgroundColor="#130031"
                showNavInfo={false}
              />
            </Suspense>

            {/* Overlay Badges */}
            <div className="absolute top-4 left-4 z-10 flex items-center gap-2 pointer-events-none">
              <span className="px-2.5 py-1 rounded-lg bg-[#1F044D]/90 border border-[#CCFFFF]/30 text-xs font-mono text-[#F8FAFC] shadow-md backdrop-blur-md">
                Renderer: <strong>WebGL 3D (Emissive Materials + Sticky Drag)</strong>
              </span>
            </div>
          </GlassPanel>
        ) : (
          <GlassPanel className="relative w-full h-[680px] min-h-[600px] overflow-hidden rounded-2xl border border-[#CCFFFF]/25 bg-[#130031] shadow-2xl">
            <ForceGraph2D
              ref={fg2dRef}
              graphData={data}
              enableNodeDrag={true}
              onNodeDrag={handle2DNodeDrag}
              onNodeDragEnd={handle2DNodeDragEnd}
              onEngineStop={() => fg2dRef.current?.zoomToFit(400, 60)}
              nodeCanvasObject={(node: any, ctx: CanvasRenderingContext2D, globalScale: number) => {
                const label = node.name
                const r = node.size || 8

                // Glowing halo
                ctx.save()
                ctx.beginPath()
                ctx.arc(node.x, node.y, r + 2, 0, 2 * Math.PI, false)
                ctx.fillStyle = node.color
                ctx.shadowColor = node.color
                ctx.shadowBlur = 12
                ctx.fill()
                ctx.restore()

                // Ownerless warm apricot outer ring
                if (node.ownerless) {
                  ctx.beginPath()
                  ctx.arc(node.x, node.y, r + 5, 0, 2 * Math.PI, false)
                  ctx.strokeStyle = '#FFB686'
                  ctx.lineWidth = 2 / globalScale
                  ctx.stroke()
                }

                // Crisp text label
                const fontSize = Math.max(10, 12 / globalScale)
                ctx.font = `${fontSize}px monospace`
                ctx.textAlign = 'center'
                ctx.textBaseline = 'top'
                ctx.fillStyle = '#F0F6FF'
                ctx.fillText(label, node.x, node.y + r + 4)
              }}
              onNodeClick={(node: any) => {
                setSelectedNode(node)
              }}
              linkColor={() => 'rgba(64, 153, 255, 0.35)'}
              linkWidth={1.2}
              backgroundColor="#130031"
            />

            <div className="absolute top-4 left-4 z-10 pointer-events-none">
              <span className="px-2.5 py-1 rounded-lg bg-[#1F044D]/90 border border-[#CCFFFF]/30 text-xs font-mono text-[#F0F6FF] shadow-md backdrop-blur-md">
                Renderer: <strong>2D Canvas Constellation (Sticky Drag)</strong>
              </span>
            </div>
          </GlassPanel>
        )}
      </div>

      {/* Side Inspector Drawer for Selected Constellation Node */}
      <SidePanel
        isOpen={Boolean(selectedNode)}
        onClose={() => setSelectedNode(null)}
        title={selectedNode?.name || 'Constellation Node'}
        eyebrow="FLAG DOSSIER SUMMARY"
      >
        {selectedNode && (
          <div className="space-y-6">
            <div>
              <span className="text-xs font-mono text-slate-400 uppercase">Feature Flag</span>
              <div className="text-xl font-mono text-[#CCFFFF] mt-1 p-3 rounded-xl bg-[#130031] border border-[#CCFFFF]/30 font-bold">
                {selectedNode.name}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <span className="text-xs font-mono text-slate-400 uppercase">Risk Level</span>
                <div className="mt-1">
                  <RiskBadge level={selectedNode.risk_level || 'low'} score={selectedNode.risk_score} />
                </div>
              </div>
              <div>
                <span className="text-xs font-mono text-slate-400 uppercase">Ownership</span>
                <div className="mt-1 text-xs font-mono">
                  {selectedNode.ownerless ? (
                    <span className="text-[#FFB686] font-semibold">Ownerless Flag (High Priority)</span>
                  ) : (
                    <span className="text-slate-300">{(selectedNode.owners || []).join(', ')}</span>
                  )}
                </div>
              </div>
            </div>

            {selectedNode.description && (
              <div>
                <span className="text-xs font-mono text-slate-400 uppercase">Description</span>
                <p className="text-sm text-slate-300 mt-1">{selectedNode.description}</p>
              </div>
            )}

            <button
              type="button"
              onClick={() => {
                onSelectFlag(selectedNode.name)
                setSelectedNode(null)
              }}
              className="w-full py-2.5 rounded-xl bg-gradient-to-r from-[#CCFFFF] to-[#CCFFFF] hover:from-[#99FFFF] hover:to-[#CCFFFF] text-white font-medium text-xs font-mono transition-all shadow-lg shadow-[#CCFFFF]/30"
            >
              Open Full Dossier Evidence →
            </button>
          </div>
        )}
      </SidePanel>
    </div>
  )
}

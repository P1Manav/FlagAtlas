import React, { useEffect, useState, useMemo, useCallback } from 'react'
import {
  ReactFlow,
  Controls,
  Background,
  MiniMap,
  useNodesState,
  useEdgesState,
  MarkerType,
  ReactFlowProvider,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import dagre from 'dagre'
import { api } from '../api/client'
import type {
  AttackSurfaceResponse,
  AttackSurfaceNode,
  AttackSurfaceEdge,
  AttackSurfaceFlaw,
} from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { MermaidViewer } from '../ui/MermaidViewer'
import { GlassPanel, Segmented, MonoLabel, SidePanel, StatusPill, RiskBadge } from '../ui'
import {
  ShieldAlert,
  AlertTriangle,
  FileCode,
  Globe,
  Lock,
  Layers,
  CheckCircle2,
  RefreshCw,
  Eye,
  Filter,
  Search,
  X,
  Code2,
  Terminal,
  Activity,
  ArrowRight,
  SlidersHorizontal,
  Network,
  Maximize2,
} from 'lucide-react'

// Dagre layout for Attack Surface Graph (Flags -> Files -> Endpoints)
const getDagreAttackLayout = (nodes: any[], edges: any[]) => {
  const dagreGraph = new dagre.graphlib.Graph()
  dagreGraph.setDefaultEdgeLabel(() => ({}))
  dagreGraph.setGraph({ rankdir: 'LR', nodesep: 45, ranksep: 140, marginx: 40, marginy: 40 })

  nodes.forEach((node) => {
    dagreGraph.setNode(node.id, { width: 270, height: 110 })
  })

  edges.forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target)
  })

  dagre.layout(dagreGraph)

  const layoutedNodes = nodes.map((node) => {
    const nodePos = dagreGraph.node(node.id)
    return {
      ...node,
      targetPosition: 'left',
      sourcePosition: 'right',
      position: {
        x: nodePos ? nodePos.x - 135 : 40,
        y: nodePos ? nodePos.y - 55 : 40,
      },
    }
  })

  return { nodes: layoutedNodes, edges }
}

export const AttackSurface: React.FC = () => {
  const [viewMode, setViewMode] = useState<'diagram' | 'interactive'>('diagram')
  const [data, setData] = useState<AttackSurfaceResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [selectedNodeData, setSelectedNodeData] = useState<any | null>(null)
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)

  // Mermaid Data
  const [mermaidData, setMermaidData] = useState<{
    mermaid: string
    meta: any
    node_index: Record<string, any>
  } | null>(null)

  const [nodes, setNodes, onNodesChange] = useNodesState<any>([])
  const [edges, setEdges, onEdgesChange] = useEdgesState<any>([])

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [res, mmd] = await Promise.all([
        api.getAttackSurface(),
        api.getAttackSurfaceMermaid(undefined, categoryFilter !== 'all' ? categoryFilter : undefined),
      ])
      setData(res)
      setMermaidData(mmd)
    } catch (err: any) {
      console.error('Failed to load attack surface:', err)
    } finally {
      setLoading(false)
    }
  }, [categoryFilter])

  useEffect(() => {
    loadData()
  }, [loadData])

  // Map of vulnerable endpoints
  const vulnEndpointMap = useMemo(() => {
    const map = new Map<string, AttackSurfaceFlaw>()
    if (data?.flaws) {
      for (const flaw of data.flaws) {
        if (flaw.status === 'vulnerable') {
          map.set(flaw.endpoint, flaw)
        }
      }
    }
    return map
  }, [data?.flaws])

  // Path highlighting logic for interactive canvas
  const activeConnectedIds = useMemo(() => {
    if (!selectedNodeId || !data) return null
    const connected = new Set<string>([selectedNodeId])

    // Find 1-hop and 2-hop connected nodes
    data.edges?.forEach((e) => {
      if (e.source === selectedNodeId) connected.add(e.target)
      if (e.target === selectedNodeId) connected.add(e.source)
    })
    return connected
  }, [selectedNodeId, data])

  // Construct Dagre ReactFlow Graph
  useEffect(() => {
    if (!data?.nodes || !data?.edges) return

    const rawNodes = data.nodes
      .filter((n) => {
        if (categoryFilter === 'all') return true
        if (n.type === 'endpoint') return n.category === categoryFilter
        return true
      })
      .map((n) => {
        const isSelected = selectedNodeId === n.id
        const inActive = activeConnectedIds ? activeConnectedIds.has(n.id) : true
        const isVuln = n.type === 'endpoint' && vulnEndpointMap.has(n.path || n.name || '')
        const isCrit = n.is_critical || n.category === 'payment' || n.category === 'auth'

        let typeBadge = 'ENDPOINT'
        let badgeColor = 'bg-slate-800 text-slate-300'
        let borderColor = 'border-slate-800'

        if (n.type === 'flag') {
          typeBadge = 'FLAG'
          badgeColor = 'bg-cyan-500/10 text-cyan-400 border-cyan-500/20'
          borderColor = 'border-cyan-500/30'
        } else if (n.type === 'file') {
          typeBadge = 'FILE'
          badgeColor = 'bg-indigo-500/10 text-indigo-400 border-indigo-500/20'
          borderColor = 'border-indigo-500/30'
        } else if (isVuln) {
          typeBadge = 'VULNERABLE'
          badgeColor = 'bg-pink-500/20 text-pink-400 border-pink-500/40 animate-pulse'
          borderColor = 'border-pink-500/60 shadow-[0_0_20px_rgba(236,72,153,0.3)]'
        } else if (isCrit) {
          typeBadge = 'CRITICAL'
          badgeColor = 'bg-red-500/10 text-red-400 border-red-500/20'
          borderColor = 'border-red-500/40'
        }

        return {
          id: n.id,
          data: {
            label: (
              <div className="p-3 text-left font-sans select-none">
                <div className="flex items-center justify-between gap-2 mb-1.5">
                  <span className={`text-[9px] font-mono uppercase px-1.5 py-0.5 rounded border ${badgeColor}`}>
                    {typeBadge}
                  </span>
                  {n.method && (
                    <span className="text-[10px] font-mono px-1 rounded bg-white/5 text-slate-300">
                      {n.method}
                    </span>
                  )}
                </div>

                <div className="font-semibold text-xs text-[#EAF0FF] truncate" title={n.name || n.label}>
                  {n.name || n.label}
                </div>

                <div className="mt-2 pt-1.5 border-t border-white/5 flex items-center justify-between text-[10px] font-mono text-slate-400">
                  <span className="capitalize">{n.category || 'general'}</span>
                  <span className="text-cyan-400 hover:underline">Inspect →</span>
                </div>
              </div>
            ),
            rawNode: n,
          },
          style: {
            backgroundColor: '#1F044D',
            borderRadius: 14,
            border: `1px solid rgba(255,255,255,${isSelected ? '0.4' : '0.1'})`,
            boxShadow: isSelected ? '0 0 20px rgba(56, 189, 248, 0.4)' : 'none',
            opacity: inActive ? 1 : 0.15,
            width: 270,
            transition: 'opacity 0.2s ease, box-shadow 0.2s ease',
          },
          className: borderColor,
        }
      })

    const visibleNodeIds = new Set(rawNodes.map((n) => n.id))

    const rawEdges = data.edges
      .filter((e) => visibleNodeIds.has(e.source) && visibleNodeIds.has(e.target))
      .map((e) => {
        const isVulnEdge =
          e.source.includes('stats') ||
          e.target.includes('stats') ||
          e.label?.toLowerCase().includes('exposes')

        const inActive =
          activeConnectedIds
            ? activeConnectedIds.has(e.source) && activeConnectedIds.has(e.target)
            : true

        return {
          id: (e as any).id || `e_${e.source}_${e.target}`,
          source: e.source,
          target: e.target,
          label: e.label,
          type: 'smoothstep',
          animated: isVulnEdge,
          style: {
            stroke: isVulnEdge ? '#EC4899' : '#475569',
            strokeWidth: isVulnEdge ? 2.5 : 1.5,
            opacity: inActive ? 1 : 0.15,
          },
          labelStyle: { fill: '#94A3B8', fontSize: 10, fontFamily: 'monospace' },
          labelBgStyle: { fill: '#130031', fillOpacity: 0.8 },
          markerEnd: {
            type: MarkerType.ArrowClosed,
            color: isVulnEdge ? '#EC4899' : '#475569',
          },
        }
      })

    const layouted = getDagreAttackLayout(rawNodes, rawEdges)
    setNodes(layouted.nodes)
    setEdges(layouted.edges)
  }, [data, categoryFilter, selectedNodeId, activeConnectedIds, vulnEndpointMap, setNodes, setEdges])

  const handleNodeClick = useCallback((_event: React.MouseEvent, node: any) => {
    setSelectedNodeId(node.id)
    setSelectedNodeData(node.data?.rawNode)
  }, [])

  const handleMermaidNodeClick = (nodeId: string, nodeData: any) => {
    setSelectedNodeId(nodeId)
    setSelectedNodeData({
      id: nodeId,
      name: nodeData.route || nodeData.flag || nodeData.file || nodeId,
      type: nodeData.kind,
      category: nodeData.category,
      status: nodeData.status,
      file: nodeData.file,
      guards: nodeData.guards,
    })
  }

  return (
    <div className="space-y-4 flex flex-col min-h-[calc(100vh-10rem)]">
      {/* Header and Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="PERIMETER MAPPING" coordinate="ATK-002 / TIER-3" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#EAF0FF] flex items-center space-x-2.5 mt-1">
            <ShieldAlert className="w-7 h-7 text-pink-400" />
            <span>Attack Surface Topology</span>
          </h1>
          <p className="text-xs font-mono text-[#8FA0C4] mt-1">
            Three-tier dependency graph linking Feature Flags → Source Files → HTTP Endpoints. Identifies UI-hidden / API-open routes.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* Category Filter */}
          <div className="flex items-center gap-1.5 p-1 rounded-xl bg-[#130031] border border-white/10 text-xs font-mono">
            <Filter className="w-3.5 h-3.5 text-slate-400 ml-2" />
            {['all', 'auth', 'payment', 'admin'].map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategoryFilter(cat)}
                className={`px-2.5 py-1 rounded-lg capitalize transition-colors ${
                  categoryFilter === cat
                    ? 'bg-[#2E0973] text-[#E8B04B] border border-amber-500/30'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>

          {/* View Toggle */}
          <Segmented
            options={[
              { id: 'diagram', label: 'Diagram View', icon: <Layers className="w-3.5 h-3.5 text-cyan-400" /> },
              { id: 'interactive', label: 'Interactive Canvas', icon: <Network className="w-3.5 h-3.5 text-[#E8B04B]" /> },
            ]}
            value={viewMode}
            onChange={(val) => setViewMode(val)}
          />

          <PageHelpButton tabId="attack" />
        </div>
      </div>

      {/* Flaws Banner if Flaws Detected */}
      {data?.flaws && data.flaws.length > 0 && (
        <GlassPanel className="p-4 border-pink-500/30 bg-pink-500/5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-pink-500/20 text-pink-400">
              <ShieldAlert className="w-5 h-5 animate-pulse" />
            </div>
            <div>
              <h4 className="text-xs font-mono uppercase text-pink-400 font-semibold tracking-wider">
                Live Attack Surface Probe Finding
              </h4>
              <p className="text-xs text-slate-300 mt-0.5">
                Route <code className="text-cyan-300 font-mono">/admin/stats</code> responds with HTTP 200 while UI flag <code className="text-[#E8B04B] font-mono">admin_panel_ui</code> is disabled!
              </p>
            </div>
          </div>
          <span className="px-2.5 py-1 rounded-lg bg-pink-500/20 text-pink-300 border border-pink-500/40 text-[10px] font-mono shrink-0">
            UI-HIDDEN / API-OPEN
          </span>
        </GlassPanel>
      )}

      {/* Main Content */}
      <div className="flex-1 min-h-[580px] flex flex-col">
        {viewMode === 'diagram' ? (
          <MermaidViewer
            code={mermaidData?.mermaid || 'flowchart LR\n    A[Loading Perimeter...]'}
            nodeIndex={mermaidData?.node_index || {}}
            onNodeClick={handleMermaidNodeClick}
            statusCounts={{
              critical: mermaidData?.meta?.endpoint_count,
              vulnerable: 1,
            }}
            title="Perimeter Dependency Graph (3-Tier Clustered)"
            className="flex-1 min-h-[580px]"
          />
        ) : (
          <GlassPanel className="relative w-full h-[680px] min-h-[600px] overflow-hidden rounded-2xl border border-[#CCFFFF]/25 bg-[#130031] shadow-2xl">
            <div className="w-full h-full relative" style={{ width: '100%', height: '100%' }}>
              <ReactFlowProvider>
                <ReactFlow
                  nodes={nodes}
                  edges={edges}
                  onNodesChange={onNodesChange}
                  onEdgesChange={onEdgesChange}
                  onNodeClick={handleNodeClick}
                  nodesDraggable={true}
                  fitView
                  fitViewOptions={{ padding: 0.15 }}
                  minZoom={0.2}
                  maxZoom={2.0}
                  style={{ width: '100%', height: '100%' }}
                  className="bg-graticule w-full h-full"
                >
                  <Background color="#CCFFFF" gap={24} size={0.7} className="opacity-15" />
                  <Controls className="bg-[#1F044D] border-[#CCFFFF]/30 fill-slate-200 [&_button]:border-[#CCFFFF]/20 [&_button]:bg-[#1F044D] [&_button:hover]:bg-[#2E0973]" />
                  <MiniMap
                    nodeColor={(node: any) => {
                      if (node.data?.rawNode?.type === 'flag') return '#CCFFFF'
                      if (node.data?.rawNode?.type === 'file') return '#99FFFF'
                      return '#EF4444'
                    }}
                    className="bg-[#1F044D]/90 border border-[#CCFFFF]/25 rounded-xl overflow-hidden shadow-xl"
                  />
                </ReactFlow>
              </ReactFlowProvider>

              <div className="absolute top-4 left-4 z-10 flex items-center gap-2 pointer-events-none">
                <span className="px-2.5 py-1 rounded-lg bg-[#1F044D]/90 border border-[#CCFFFF]/30 text-xs font-mono text-[#F8FAFC] shadow-md backdrop-blur-md">
                  Tiers: <strong>Flags (Left) → Files (Center) → Endpoints (Right)</strong>
                </span>
                {selectedNodeId && (
                  <button
                    type="button"
                    onClick={() => setSelectedNodeId(null)}
                    className="pointer-events-auto px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-mono text-[#FFB686]"
                  >
                    Clear Selection
                  </button>
                )}
              </div>
            </div>
          </GlassPanel>
        )}
      </div>

      {/* Side Inspector Drawer */}
      <SidePanel
        isOpen={Boolean(selectedNodeData)}
        onClose={() => {
          setSelectedNodeData(null)
          setSelectedNodeId(null)
        }}
        title={selectedNodeData?.name || selectedNodeData?.id || 'Perimeter Node'}
        eyebrow="ATTACK SURFACE INSPECTOR"
      >
        {selectedNodeData && (
          <div className="space-y-6">
            <div>
              <span className="text-xs font-mono text-slate-400 uppercase">Node Identifier</span>
              <div className="text-lg font-mono text-cyan-300 mt-1 p-2.5 rounded-xl bg-[#130031] border border-white/10">
                {selectedNodeData.name || selectedNodeData.id}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <span className="text-xs font-mono text-slate-400 uppercase">Tier / Type</span>
                <div className="mt-1 text-xs font-mono uppercase text-[#EAF0FF]">
                  {selectedNodeData.type}
                </div>
              </div>
              {selectedNodeData.category && (
                <div>
                  <span className="text-xs font-mono text-slate-400 uppercase">Category</span>
                  <div className="mt-1 text-xs font-mono uppercase text-[#E8B04B]">
                    {selectedNodeData.category}
                  </div>
                </div>
              )}
            </div>

            {selectedNodeData.file && (
              <div>
                <span className="text-xs font-mono text-slate-400 uppercase">Source File</span>
                <div className="mt-1 text-xs font-mono text-slate-300 p-2.5 rounded-xl bg-[#130031] border border-white/10 flex items-center justify-between">
                  <span>{selectedNodeData.file}</span>
                  <FileCode className="w-4 h-4 text-slate-400" />
                </div>
              </div>
            )}

            {selectedNodeData.guards && selectedNodeData.guards.length > 0 && (
              <div>
                <span className="text-xs font-mono text-slate-400 uppercase">Governing Flag Guards</span>
                <div className="mt-2 space-y-1">
                  {selectedNodeData.guards.map((g: string) => (
                    <div
                      key={g}
                      className="text-xs font-mono text-[#E8B04B] p-2 rounded-lg bg-amber-500/10 border border-amber-500/20"
                    >
                      {g}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {selectedNodeData.name === '/admin/stats' && (
              <GlassPanel className="p-4 border-pink-500/30 bg-pink-500/10">
                <div className="flex items-start gap-2.5">
                  <AlertTriangle className="w-4 h-4 text-pink-400 shrink-0 mt-0.5" />
                  <div>
                    <h5 className="text-xs font-mono font-semibold text-pink-300 uppercase">
                      Architecture Flaw: UI-Hidden / API-Open
                    </h5>
                    <p className="text-xs text-slate-300 mt-1">
                      The admin panel frontend tab hides the stats widget when flag is off, but the backend endpoint does not enforce authorization or flag checks!
                    </p>
                  </div>
                </div>
              </GlassPanel>
            )}
          </div>
        )}
      </SidePanel>
    </div>
  )
}

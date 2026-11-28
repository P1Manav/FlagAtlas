import React, { useEffect, useState, useCallback } from 'react'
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
import type { FlowNode, FlowEdge } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { MermaidViewer } from '../ui/MermaidViewer'
import { GlassPanel, Segmented, MonoLabel, SidePanel, StatusPill } from '../ui'
import {
  GitBranch,
  RotateCcw,
  Layers,
  Network,
  FileCode,
  ShieldAlert,
} from 'lucide-react'

// Tier categorization for balanced, readable Left-to-Right DAG layout
const getNodeTier = (id: string, endpoint: string = ''): number => {
  const norm = (id + ' ' + endpoint).toLowerCase()
  if (norm.includes('entry') || id === '/' || id === 'login' || id === 'logout') return 0
  if (norm.includes('products') || norm.includes('cart') || norm.includes('switch_identity') || norm.includes('health')) return 1
  if (norm.includes('checkout') || norm.includes('admin_ui') || id === 'admin') return 2
  if (norm.includes('payment') || norm.includes('stats') || norm.includes('admin_stats')) return 3
  return 4 // Diagnostic & scenario APIs
}

// Architectural deterministic layout engine for clean flow topology
const getLayoutedElements = (nodes: any[], edges: any[], _direction = 'LR') => {
  let shelfIndex = 0
  const layoutedNodes = nodes.map((node) => {
    const raw = node.data?.rawNode || {}
    const ep = (raw.endpoint || raw.route || '').toLowerCase()
    const nid = node.id.toLowerCase()

    let x = 50
    let y = 200

    if (nid === 'entry' || ep === '/') {
      x = 50
      y = 200
    } else if (ep === '/products' || ep.includes('product') || ep.includes('catalog')) {
      x = 420
      y = 80
    } else if (ep === '/login' || nid === 'login') {
      x = 420
      y = 230
    } else if (ep === '/lab' || nid.includes('scenario_lab')) {
      x = 420
      y = 380
    } else if (ep.includes('/checkout/new') || nid.includes('checkout_new')) {
      x = 800
      y = 60
    } else if (ep.includes('/checkout/old') || nid.includes('checkout_old') || ep.includes('checkout')) {
      x = 800
      y = 200
    } else if (ep.includes('cart_add') || nid.includes('cart_add')) {
      x = 800
      y = 340
    } else if (ep.includes('cart_clear') || nid.includes('cart_clear')) {
      x = 800
      y = 470
    } else if (ep.includes('payment') || nid.includes('payment')) {
      x = 1180
      y = 120
    } else if (ep === '/admin' || nid === 'admin_ui' || nid === 'admin') {
      x = 1180
      y = 260
    } else if (ep.includes('admin/stats') || nid.includes('admin_stats')) {
      x = 1180
      y = 400
    } else {
      // Diagnostic, Utility & Lab APIs on the lower shelf
      const col = shelfIndex % 4
      const row = Math.floor(shelfIndex / 4)
      x = 50 + col * 380
      y = 620 + row * 140
      shelfIndex++
    }

    return {
      ...node,
      targetPosition: 'left',
      sourcePosition: 'right',
      position: { x, y },
    }
  })

  return { nodes: layoutedNodes, edges }
}

export const FlowRoutes: React.FC = () => {
  const [viewMode, setViewMode] = useState<'diagram' | 'interactive'>('diagram')
  const [nodes, setNodes, onNodesChange] = useNodesState<any>([])
  const [edges, setEdges, onEdgesChange] = useEdgesState<any>([])
  const [loading, setLoading] = useState(true)
  const [simulatedOverrides, setSimulatedOverrides] = useState<Record<string, boolean>>({})

  // Mermaid data
  const [mermaidData, setMermaidData] = useState<{
    mermaid: string
    meta: any
    node_index: Record<string, any>
  } | null>(null)

  // Selected node for Side Inspector
  const [selectedNodeData, setSelectedNodeData] = useState<any | null>(null)

  const formatFlowData = useCallback((rawNodes: FlowNode[], rawEdges: FlowEdge[]) => {
    const formattedNodes = rawNodes.map((n) => {
      const isVuln = n.status === 'vulnerable'
      const isActive = n.status === 'active'
      const isBlocked = n.status === 'blocked'

      // Strict 3 status colors: Good=Green, Warning/Middle=Yellow/Orange, Bad=Red
      let borderClass = 'border-slate-700'
      let dotColor = 'bg-slate-400'
      if (isActive) {
        borderClass = 'border-emerald-500/50 shadow-[0_0_16px_rgba(34,197,94,0.3)]'
        dotColor = 'bg-emerald-400'
      } else if (isBlocked) {
        borderClass = 'border-[#FFB686]/50 shadow-[0_0_16px_rgba(255,182,134,0.3)]'
        dotColor = 'bg-[#FFB686]'
      } else if (isVuln) {
        borderClass = 'border-rose-500/60 shadow-[0_0_24px_rgba(239,68,68,0.4)] animate-pulse'
        dotColor = 'bg-rose-400 animate-ping'
      }

      return {
        id: n.id,
        data: {
          label: (
            <div className="p-3 text-left font-sans select-none">
              <div className="flex items-center justify-between gap-2 mb-1.5">
                <span className="flex items-center gap-1.5 text-xs font-semibold text-[#F8FAFC] truncate">
                  <span className={`w-2 h-2 rounded-full ${dotColor}`} />
                  {n.label}
                </span>
                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white/10 text-[#CCFFFF] border border-[#CCFFFF]/20">
                  {n.endpoint || '/'}
                </span>
              </div>

              {n.guard_flag && (
                <div className="text-[10px] font-mono text-[#FFB686] truncate flex items-center gap-1">
                  <span className="opacity-60 text-slate-400">guard:</span>
                  <span>{n.guard_flag}</span>
                </div>
              )}

              <div className="mt-2.5 pt-2 border-t border-white/10 flex items-center justify-between text-[10px] font-mono">
                <StatusPill status={n.status} />
                <span className="text-slate-400 hover:text-[#CCFFFF] transition-colors">
                  Inspect & Sim →
                </span>
              </div>
            </div>
          ),
          rawNode: n,
        },
        style: {
          backgroundColor: '#1F044D',
          borderRadius: 14,
          border: '1px solid rgba(204, 255, 255, 0.25)',
          boxShadow: 'inset 0 1px 0 rgba(255, 255, 255, 0.22), 0 8px 24px rgba(0,0,0,0.6)',
          width: 280,
          color: '#F8FAFC',
        },
        className: `hover:border-[#CCFFFF]/80 transition-all ${borderClass}`,
      }
    })

    const formattedEdges = rawEdges.map((e) => {
      const edgeId = e.id || `e_${e.source}_${e.target}`
      const isVulnEdge = edgeId.includes('stats') || e.label?.toLowerCase().includes('monitors') || e.label?.toLowerCase().includes('unauthenticated')
      return {
        id: edgeId,
        source: e.source,
        target: e.target,
        label: e.label,
        type: 'smoothstep',
        animated: Boolean(isVulnEdge),
        style: {
          stroke: isVulnEdge ? '#EF4444' : '#CCFFFF',
          strokeWidth: isVulnEdge ? 2.5 : 1.8,
          opacity: isVulnEdge ? 1 : 0.75,
        },
        labelStyle: { fill: '#CCFFFF', fontSize: 10, fontFamily: 'monospace' },
        labelBgStyle: { fill: '#130031', fillOpacity: 0.9 },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: isVulnEdge ? '#EF4444' : '#CCFFFF',
        },
      }
    })

    return getLayoutedElements(formattedNodes, formattedEdges, 'LR')
  }, [])

  const loadFlow = useCallback(async () => {
    setLoading(true)
    try {
      const [flowRes, mmdRes] = await Promise.all([api.getFlowRoutes(), api.getFlowMermaid('production')])
      const { nodes: layoutedNodes, edges: layoutedEdges } = formatFlowData(
        flowRes.nodes || [],
        flowRes.edges || []
      )
      setNodes(layoutedNodes)
      setEdges(layoutedEdges)
      setMermaidData(mmdRes)
      setSimulatedOverrides({})
    } catch (err: any) {
      console.error('Failed to load flow routes:', err)
    } finally {
      setLoading(false)
    }
  }, [formatFlowData, setNodes, setEdges])

  useEffect(() => {
    loadFlow()
  }, [loadFlow])

  // Automatically refresh if interactive canvas is shown and nodes are unpopulated
  useEffect(() => {
    if (viewMode === 'interactive' && nodes.length === 0 && !loading) {
      loadFlow()
    }
  }, [viewMode, nodes.length, loading, loadFlow])

  const handleSimulateToggle = async (flagName: string) => {
    const currentSim = simulatedOverrides[flagName] ?? true
    const nextSim = !currentSim
    const newOverrides = { ...simulatedOverrides, [flagName]: nextSim }
    setSimulatedOverrides(newOverrides)

    try {
      const res = await api.simulateFlow(newOverrides)
      const { nodes: layoutedNodes, edges: layoutedEdges } = formatFlowData(
        res.nodes || [],
        res.edges || []
      )
      setNodes(layoutedNodes)
      setEdges(layoutedEdges)

      // Also update side inspector if selected
      if (selectedNodeData?.guard_flag === flagName) {
        setSelectedNodeData((prev: any) => ({
          ...prev,
          simulated_enabled: nextSim,
        }))
      }
    } catch (err) {
      console.error('Simulation failed:', err)
    }
  }

  const handleNodeClick = useCallback(
    (_event: React.MouseEvent, node: any) => {
      const raw = node.data?.rawNode as FlowNode
      setSelectedNodeData(raw)
    },
    []
  )

  const handleMermaidNodeClick = (nodeId: string, nodeData: any) => {
    setSelectedNodeData({
      id: nodeId,
      label: nodeData.route || nodeId,
      endpoint: nodeData.route,
      guard_flag: nodeData.guards?.[0],
      status: nodeData.status || 'active',
      file: nodeData.file,
    })
  }

  return (
    <div className="space-y-4 flex flex-col min-h-[calc(100vh-10rem)]">
      {/* Header and Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <MonoLabel text="TOPOLOGY" coordinate="FLOW-001 / DAG-LR" accent />
          </div>
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#F8FAFC] flex items-center space-x-2.5 mt-1">
            <GitBranch className="w-7 h-7 text-[#CCFFFF]" />
            <span>Interactive Flow Routes</span>
          </h1>
          <p className="text-xs font-mono text-[#8FA0C4] mt-1">
            Hierarchical routing DAG connecting storefront entry points, gated business logic, and payment checkout flows.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* View Mode Toggle */}
          <Segmented
            options={[
              { id: 'diagram', label: 'Diagram View', icon: <Layers className="w-3.5 h-3.5 text-[#CCFFFF]" /> },
              { id: 'interactive', label: 'Interactive Canvas', icon: <Network className="w-3.5 h-3.5 text-[#99FFFF]" /> },
            ]}
            value={viewMode}
            onChange={(val) => setViewMode(val)}
          />

          {viewMode === 'interactive' && (
            <button
              type="button"
              onClick={loadFlow}
              title="Reset node positions to default architectural layout"
              className="px-3 py-1.5 bg-[#1F044D] hover:bg-[#2E0973] border border-[#CCFFFF]/30 text-xs font-mono text-slate-200 hover:text-[#CCFFFF] rounded-xl transition flex items-center space-x-1.5 shadow"
            >
              <RotateCcw className="w-3.5 h-3.5 text-[#CCFFFF]" />
              <span>Reset Layout</span>
            </button>
          )}

          <PageHelpButton tabId="flow" />

          {Object.keys(simulatedOverrides).length > 0 && (
            <button
              onClick={loadFlow}
              className="px-3 py-1.5 bg-[#FFB686]/10 hover:bg-[#FFB686]/20 text-[#FFB686] border border-[#FFB686]/30 text-xs font-mono rounded-xl transition flex items-center space-x-1.5 shadow"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Reset Sim ({Object.keys(simulatedOverrides).length})</span>
            </button>
          )}
        </div>
      </div>

      {/* Main Graph Content */}
      <div className="flex-1 min-h-[660px] flex flex-col">
        {viewMode === 'diagram' ? (
          <MermaidViewer
            code={mermaidData?.mermaid || 'flowchart LR\n    A[Loading Flow...]'}
            nodeIndex={mermaidData?.node_index || {}}
            onNodeClick={handleMermaidNodeClick}
            statusCounts={{
              active: mermaidData?.meta?.active_count,
              blocked: mermaidData?.meta?.blocked_count,
              vulnerable: mermaidData?.meta?.vulnerable_count,
            }}
            title="Production Route Graph (Clustered)"
            className="flex-1 min-h-[660px]"
          />
        ) : (
          <GlassPanel className="relative w-full h-[680px] min-h-[600px] overflow-hidden rounded-2xl border border-[#CCFFFF]/25 bg-[#130031] shadow-2xl">
            {loading ? (
              <div className="w-full h-full flex flex-col items-center justify-center text-xs font-mono text-slate-400 gap-3">
                <RotateCcw className="w-6 h-6 animate-spin text-[#CCFFFF]" />
                <span>Loading Interactive Flow Topology...</span>
              </div>
            ) : nodes.length === 0 ? (
              <div className="w-full h-full flex flex-col items-center justify-center text-xs font-mono text-slate-400 gap-3">
                <p>No route nodes loaded.</p>
                <button
                  type="button"
                  onClick={loadFlow}
                  className="btn-3d-primary px-4 py-2 rounded-xl text-xs font-mono text-white"
                >
                  Reload Flow Graph
                </button>
              </div>
            ) : (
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
                    fitViewOptions={{ padding: 0.15, minZoom: 0.45, maxZoom: 1.2 }}
                    minZoom={0.2}
                    maxZoom={2.0}
                    style={{ width: '100%', height: '100%' }}
                    className="bg-graticule w-full h-full"
                  >
                    <Background color="#CCFFFF" gap={28} size={0.7} className="opacity-15" />
                    <Controls className="bg-[#1F044D] border-[#CCFFFF]/30 fill-slate-200 [&_button]:border-[#CCFFFF]/20 [&_button]:bg-[#1F044D] [&_button:hover]:bg-[#2E0973]" />
                    <MiniMap
                      nodeColor={(node: any) => {
                        const status = node.data?.rawNode?.status
                        if (status === 'active') return '#22C55E'
                        if (status === 'blocked') return '#FFB686'
                        if (status === 'vulnerable') return '#EF4444'
                        return '#64748B'
                      }}
                      className="bg-[#1F044D]/90 border border-[#CCFFFF]/25 rounded-xl overflow-hidden shadow-xl"
                    />
                  </ReactFlow>
                </ReactFlowProvider>

                <div className="absolute bottom-4 left-4 z-10 flex items-center gap-2 pointer-events-none">
                  <span className="px-2.5 py-1 rounded-lg bg-[#1F044D]/90 border border-[#CCFFFF]/30 text-xs font-mono text-[#F8FAFC] shadow-md backdrop-blur-md">
                    Layout: <strong>Multi-Tier DAG</strong>
                  </span>
                  <span className="px-2.5 py-1 rounded-lg bg-[#1F044D]/90 border border-[#CCFFFF]/30 text-xs font-mono text-[#CCFFFF] shadow-md backdrop-blur-md">
                    Direction: <strong>LR (Left to Right)</strong>
                  </span>
                </div>
              </div>
            )}
          </GlassPanel>
        )}
      </div>

      {/* Side Inspector Drawer */}
      <SidePanel
        isOpen={Boolean(selectedNodeData)}
        onClose={() => setSelectedNodeData(null)}
        title={selectedNodeData?.label || selectedNodeData?.endpoint || 'Route Inspector'}
        eyebrow="ROUTE INSPECTION & SIMULATION"
      >
        {selectedNodeData && (
          <div className="space-y-6">
            <div>
              <span className="text-xs font-mono text-slate-400 uppercase">Endpoint Path</span>
              <div className="text-lg font-mono text-[#CCFFFF] mt-1 p-2.5 rounded-xl bg-[#130031] border border-[#CCFFFF]/30">
                {selectedNodeData.endpoint || selectedNodeData.id}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <span className="text-xs font-mono text-slate-400 uppercase">Current Status</span>
                <div className="mt-1">
                  <StatusPill status={selectedNodeData.status || 'active'} />
                </div>
              </div>
              {selectedNodeData.guard_flag && (
                <div>
                  <span className="text-xs font-mono text-slate-400 uppercase">Governing Guard</span>
                  <div className="text-xs font-mono text-[#FFB686] mt-1 truncate">
                    {selectedNodeData.guard_flag}
                  </div>
                </div>
              )}
            </div>

            {selectedNodeData.file && (
              <div>
                <span className="text-xs font-mono text-slate-400 uppercase">Source Reference</span>
                <div className="mt-1 text-xs font-mono text-slate-300 p-2.5 rounded-xl bg-[#130031] border border-white/10 flex items-center justify-between">
                  <span>{selectedNodeData.file}</span>
                  <FileCode className="w-4 h-4 text-[#CCFFFF]" />
                </div>
              </div>
            )}

            {/* Simulation Controls */}
            {selectedNodeData.guard_flag ? (
              <GlassPanel className="p-4 border border-[#FFB686]/30 bg-[#FFB686]/5">
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="text-sm font-semibold text-[#F0F6FF]">Simulate Runtime Toggle</h4>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Toggle flag &apos;{selectedNodeData.guard_flag}&apos; in memory to observe downstream routing effects.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleSimulateToggle(selectedNodeData.guard_flag)}
                    className="btn-3d-action px-3.5 py-1.5 rounded-xl text-white text-xs font-mono shrink-0 font-semibold cursor-pointer"
                  >
                    Toggle Flag
                  </button>
                </div>
              </GlassPanel>
            ) : (
              <div className="text-xs font-mono text-slate-400 p-3 rounded-xl bg-white/5 border border-white/5">
                This route has no feature flag guard (open public route).
              </div>
            )}
          </div>
        )}
      </SidePanel>
    </div>
  )
}

import React, { useEffect, useState, useCallback, useMemo } from 'react'
import {
  ReactFlow,
  Controls,
  Background,
  MiniMap,
  useNodesState,
  useEdgesState,
  MarkerType,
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
  ShieldCheck,
  ShieldAlert,
  Sparkles,
  Layers,
  Network,
  Sliders,
  FileCode,
  ExternalLink,
} from 'lucide-react'

// Dagre deterministic hierarchical layout engine
const getLayoutedElements = (nodes: any[], edges: any[], direction = 'LR') => {
  const dagreGraph = new dagre.graphlib.Graph()
  dagreGraph.setDefaultEdgeLabel(() => ({}))
  dagreGraph.setGraph({ rankdir: direction, nodesep: 50, ranksep: 90, marginx: 40, marginy: 40 })

  nodes.forEach((node) => {
    dagreGraph.setNode(node.id, { width: 260, height: 110 })
  })

  edges.forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target)
  })

  dagre.layout(dagreGraph)

  const layoutedNodes = nodes.map((node) => {
    const nodePos = dagreGraph.node(node.id)
    return {
      ...node,
      targetPosition: direction === 'LR' ? 'left' : 'top',
      sourcePosition: direction === 'LR' ? 'right' : 'bottom',
      position: {
        x: nodePos ? nodePos.x - 130 : 50,
        y: nodePos ? nodePos.y - 55 : 50,
      },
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

  const loadDiagramData = async () => {
    try {
      const data = await api.getFlowMermaid('production')
      setMermaidData(data)
    } catch (err) {
      console.error('Failed to load flow mermaid data:', err)
    }
  }

  const formatFlowData = useCallback((rawNodes: FlowNode[], rawEdges: FlowEdge[]) => {
    const formattedNodes = rawNodes.map((n) => {
      const isVuln = n.status === 'vulnerable'
      const isActive = n.status === 'active'
      const isBlocked = n.status === 'blocked'

      let borderClass = 'border-slate-700'
      let dotColor = 'bg-slate-400'
      if (isActive) {
        borderClass = 'border-emerald-500/40 shadow-[0_0_16px_rgba(34,197,94,0.15)]'
        dotColor = 'bg-emerald-400'
      } else if (isBlocked) {
        borderClass = 'border-amber-500/40 shadow-[0_0_16px_rgba(245,158,11,0.15)]'
        dotColor = 'bg-amber-400'
      } else if (isVuln) {
        borderClass = 'border-pink-500/60 shadow-[0_0_24px_rgba(236,72,153,0.3)] animate-pulse'
        dotColor = 'bg-pink-400 animate-ping'
      }

      return {
        id: n.id,
        data: {
          label: (
            <div className="p-3 text-left font-sans select-none">
              <div className="flex items-center justify-between gap-2 mb-1.5">
                <span className="flex items-center gap-1.5 text-xs font-semibold text-[#EAF0FF] truncate">
                  <span className={`w-2 h-2 rounded-full ${dotColor}`} />
                  {n.label}
                </span>
                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white/5 text-slate-300 border border-white/5">
                  {n.endpoint || '/'}
                </span>
              </div>

              {n.guard_flag && (
                <div className="text-[10px] font-mono text-[#E8B04B] truncate flex items-center gap-1">
                  <span className="opacity-60 text-slate-400">guard:</span>
                  <span>{n.guard_flag}</span>
                </div>
              )}

              <div className="mt-2.5 pt-2 border-t border-white/5 flex items-center justify-between text-[10px] font-mono">
                <StatusPill status={n.status} />
                <span className="text-slate-400 hover:text-cyan-300 transition-colors">
                  Inspect & Sim →
                </span>
              </div>
            </div>
          ),
          rawNode: n,
        },
        style: {
          backgroundColor: '#0B1020',
          borderRadius: 14,
          border: '1px solid rgba(255,255,255,0.1)',
          width: 260,
          color: '#EAF0FF',
        },
        className: `hover:border-cyan-400/50 transition-all ${borderClass}`,
      }
    })

    const formattedEdges = rawEdges.map((e) => {
      const isVulnEdge = e.id.includes('stats') || e.label?.toLowerCase().includes('monitors')
      return {
        id: e.id,
        source: e.source,
        target: e.target,
        label: e.label,
        type: 'smoothstep',
        animated: isVulnEdge,
        style: {
          stroke: isVulnEdge ? '#EC4899' : '#475569',
          strokeWidth: isVulnEdge ? 3 : 1.5,
        },
        labelStyle: { fill: '#94A3B8', fontSize: 10, fontFamily: 'monospace' },
        labelBgStyle: { fill: '#06080F', fillOpacity: 0.8 },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: isVulnEdge ? '#EC4899' : '#475569',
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
          <h1 className="text-3xl font-serif font-bold tracking-tight text-[#EAF0FF] flex items-center space-x-2.5 mt-1">
            <GitBranch className="w-7 h-7 text-[#E8B04B]" />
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
              { id: 'diagram', label: 'Diagram View', icon: <Layers className="w-3.5 h-3.5 text-cyan-400" /> },
              { id: 'interactive', label: 'Interactive Canvas', icon: <Network className="w-3.5 h-3.5 text-[#E8B04B]" /> },
            ]}
            value={viewMode}
            onChange={(val) => setViewMode(val)}
          />

          <PageHelpButton tabId="flow" />

          {Object.keys(simulatedOverrides).length > 0 && (
            <button
              onClick={loadFlow}
              className="px-3 py-1.5 bg-amber-500/10 hover:bg-amber-500/20 text-[#E8B04B] border border-amber-500/30 text-xs font-mono rounded-xl transition flex items-center space-x-1.5 shadow"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Reset Sim ({Object.keys(simulatedOverrides).length})</span>
            </button>
          )}
        </div>
      </div>

      {/* Main Graph Content */}
      <div className="flex-1 min-h-[580px] flex flex-col">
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
            className="flex-1 min-h-[580px]"
          />
        ) : (
          <GlassPanel className="relative flex-1 min-h-[580px] overflow-hidden rounded-2xl border border-white/10">
            <ReactFlow
              nodes={nodes}
              edges={edges}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onNodeClick={handleNodeClick}
              fitView
              fitViewOptions={{ padding: 0.2, minZoom: 0.75, maxZoom: 1.5 }}
              minZoom={0.3}
              maxZoom={2.0}
              className="bg-graticule"
            >
              <Background color="#1e293b" gap={24} size={1} />
              <Controls className="bg-[#0B1020] border-white/10 fill-slate-300 [&_button]:border-white/10 [&_button]:bg-[#0B1020]" />
              <MiniMap
                nodeColor={(node: any) => {
                  const status = node.data?.rawNode?.status
                  if (status === 'active') return '#22C55E'
                  if (status === 'blocked') return '#F59E0B'
                  if (status === 'vulnerable') return '#EC4899'
                  return '#64748B'
                }}
                className="bg-[#0B1020]/90 border border-white/10 rounded-xl overflow-hidden"
              />
            </ReactFlow>

            <div className="absolute top-4 left-4 z-10 flex items-center gap-2">
              <span className="px-2.5 py-1 rounded-lg bg-[#0B1020]/90 border border-white/10 text-xs font-mono text-slate-300">
                Layout: <strong>Dagre Hierarchical</strong>
              </span>
              <span className="px-2.5 py-1 rounded-lg bg-[#0B1020]/90 border border-white/10 text-xs font-mono text-slate-300">
                Direction: <strong>LR (Left to Right)</strong>
              </span>
            </div>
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
              <div className="text-lg font-mono text-cyan-300 mt-1 p-2.5 rounded-xl bg-[#06080F] border border-white/10">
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
                  <div className="text-xs font-mono text-[#E8B04B] mt-1 truncate">
                    {selectedNodeData.guard_flag}
                  </div>
                </div>
              )}
            </div>

            {selectedNodeData.file && (
              <div>
                <span className="text-xs font-mono text-slate-400 uppercase">Source Reference</span>
                <div className="mt-1 text-xs font-mono text-slate-300 p-2.5 rounded-xl bg-[#06080F] border border-white/10 flex items-center justify-between">
                  <span>{selectedNodeData.file}</span>
                  <FileCode className="w-4 h-4 text-slate-400" />
                </div>
              </div>
            )}

            {/* Simulation Controls */}
            {selectedNodeData.guard_flag ? (
              <GlassPanel className="p-4 border border-amber-500/20 bg-amber-500/5">
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="text-sm font-semibold text-[#EAF0FF]">Simulate Runtime Toggle</h4>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Toggle flag &apos;{selectedNodeData.guard_flag}&apos; in memory to observe downstream routing effects.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleSimulateToggle(selectedNodeData.guard_flag)}
                    className="px-3 py-1.5 rounded-xl bg-[#111833] hover:bg-[#1E293B] text-amber-400 border border-amber-500/30 text-xs font-mono transition-colors shrink-0"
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

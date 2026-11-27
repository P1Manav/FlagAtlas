import React, { useEffect, useState, useCallback } from 'react'
import {
  ReactFlow,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  MarkerType,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { api } from '../api/client'
import type { FlowNode, FlowEdge } from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
import { GitFork, RotateCcw, AlertTriangle, ShieldCheck, ShieldAlert, Sparkles } from 'lucide-react'

export const FlowRoutes: React.FC = () => {
  const [nodes, setNodes, onNodesChange] = useNodesState<any>([])
  const [edges, setEdges, onEdgesChange] = useEdgesState<any>([])
  const [loading, setLoading] = useState(true)
  const [simulatedOverrides, setSimulatedOverrides] = useState<Record<string, boolean>>({})

  const formatFlowData = (rawNodes: FlowNode[], rawEdges: FlowEdge[]) => {
    const formattedNodes = rawNodes.map((n, idx) => {
      let bg = '#0f172a'
      let border = '#334155'
      let text = '#f8fafc'

      if (n.status === 'active') {
        bg = '#064e3b'
        border = '#10b981'
      } else if (n.status === 'blocked') {
        bg = '#4c0519'
        border = '#f43f5e'
      } else if (n.status === 'unreachable') {
        bg = '#451a03'
        border = '#f59e0b'
      } else if (n.status === 'vulnerable') {
        bg = '#4a044e'
        border = '#d946ef'
      }

      return {
        id: n.id,
        position: n.position || { x: (idx % 3) * 260 + 50, y: Math.floor(idx / 3) * 160 + 50 },
        data: {
          label: (
            <div className="p-2 text-left font-mono">
              <div className="font-bold text-xs truncate">{n.label}</div>
              {n.endpoint && <div className="text-[10px] text-slate-300 truncate">{n.endpoint}</div>}
              {n.guard_flag && (
                <div className="text-[9px] text-cyan-300 truncate mt-1">
                  Guard: {n.guard_flag}
                </div>
              )}
              <div className="mt-1.5 flex items-center justify-between">
                <span className="text-[9px] uppercase px-1 rounded bg-black/40 font-semibold">
                  {n.status}
                </span>
                <span className="text-[8px] text-slate-400">Click to Simulate</span>
              </div>
            </div>
          ),
          rawNode: n,
        },
        style: {
          backgroundColor: bg,
          borderColor: border,
          borderWidth: 2,
          borderRadius: 8,
          color: text,
          width: 220,
        },
      }
    })

    const formattedEdges = rawEdges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.label,
      animated: e.animated ?? true,
      style: { stroke: '#64748b', strokeWidth: 2 },
      markerEnd: { type: MarkerType.ArrowClosed, color: '#64748b' },
    }))

    return { formattedNodes, formattedEdges }
  }

  const loadFlow = async () => {
    setLoading(true)
    try {
      const res = await api.getFlowRoutes()
      const { formattedNodes, formattedEdges } = formatFlowData(res.nodes || [], res.edges || [])
      setNodes(formattedNodes)
      setEdges(formattedEdges)
      setSimulatedOverrides({})
    } catch (err: any) {
      console.error('Failed to load flow routes:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadFlow()
  }, [])

  const handleNodeClick = useCallback(
    async (_event: React.MouseEvent, node: any) => {
      const raw = node.data?.rawNode as FlowNode
      if (!raw?.guard_flag) return

      const flag = raw.guard_flag
      const currentSim = simulatedOverrides[flag] ?? (raw.status === 'active')
      const nextSim = !currentSim
      const newOverrides = { ...simulatedOverrides, [flag]: nextSim }
      setSimulatedOverrides(newOverrides)

      try {
        const res = await api.simulateFlow(newOverrides)
        const { formattedNodes, formattedEdges } = formatFlowData(res.nodes || [], res.edges || [])
        setNodes(formattedNodes)
        setEdges(formattedEdges)
      } catch (err) {
        console.error('Simulation failed:', err)
      }
    },
    [simulatedOverrides, setNodes, setEdges]
  )

  return (
    <div className="space-y-4 flex flex-col h-[calc(100vh-12rem)]">
      {/* Header and Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <GitFork className="w-6 h-6 text-cyan-400" />
            <span>Interactive Flow Routes</span>
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Dynamic DAG derived from scanner endpoints and flag guards. Click any node to simulate runtime toggles.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <PageHelpButton tabId="flow" />
          {Object.keys(simulatedOverrides).length > 0 && (
            <button
              onClick={loadFlow}
              className="px-3 py-1.5 bg-amber-600 hover:bg-amber-500 text-white font-semibold text-xs rounded transition flex items-center space-x-1.5 shadow"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Reset Simulation ({Object.keys(simulatedOverrides).length} overrides active)</span>
            </button>
          )}
        </div>
      </div>

      {/* Legend Bar */}
      <div className="flex flex-wrap items-center gap-3 bg-slate-900 p-2.5 rounded-lg border border-slate-800 text-xs">
        <span className="text-slate-400 font-semibold text-[11px] uppercase">Route Statuses:</span>
        <span className="flex items-center space-x-1.5">
          <span className="w-3 h-3 rounded-full bg-emerald-500" />
          <span className="text-emerald-300">Active (Guard On)</span>
        </span>
        <span className="flex items-center space-x-1.5">
          <span className="w-3 h-3 rounded-full bg-rose-500" />
          <span className="text-rose-300">Blocked (Guard Off)</span>
        </span>
        <span className="flex items-center space-x-1.5">
          <span className="w-3 h-3 rounded-full bg-amber-500" />
          <span className="text-amber-300">Unreachable (Dep Missing)</span>
        </span>
        <span className="flex items-center space-x-1.5">
          <span className="w-3 h-3 rounded-full bg-fuchsia-500" />
          <span className="text-fuchsia-300">Vulnerable (Unprotected Endpoint)</span>
        </span>
      </div>

      {/* Flow Canvas Container */}
      <div className="flex-1 bg-slate-950 rounded-xl border border-slate-800 overflow-hidden relative shadow-2xl">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeClick={handleNodeClick}
          fitView
        >
          <Background color="#1e293b" gap={16} />
          <Controls className="bg-slate-900 border-slate-800 text-slate-100" />
        </ReactFlow>
      </div>
    </div>
  )
}

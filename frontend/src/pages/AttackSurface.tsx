import React, { useEffect, useState, useMemo, useCallback } from 'react'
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
import type {
  AttackSurfaceResponse,
  AttackSurfaceNode,
  AttackSurfaceEdge,
  AttackSurfaceFlaw,
} from '../types'
import { PageHelpButton } from '../components/HelpAndGlossary'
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
} from 'lucide-react'

export const AttackSurface: React.FC = () => {
  const [data, setData] = useState<AttackSurfaceResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [viewMode, setViewMode] = useState<'graph' | 'list'>('graph')
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [vulnOnly, setVulnOnly] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)

  const [nodes, setNodes, onNodesChange] = useNodesState<any>([])
  const [edges, setEdges, onEdgesChange] = useEdgesState<any>([])

  const loadAttackSurface = async () => {
    setLoading(true)
    try {
      const res = await api.getAttackSurface()
      setData(res)
    } catch (err: any) {
      console.error('Failed to load attack surface:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAttackSurface()
  }, [])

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

  // Compute connected graph for path highlighting
  const connectedMap = useMemo(() => {
    const adj = new Map<string, Set<string>>()
    const edgeMap = new Map<string, string[]>() // "u|v" -> [edgeId]

    if (data?.nodes && data?.edges) {
      data.nodes.forEach((n) => adj.set(n.id, new Set()))
      data.edges.forEach((e) => {
        if (!adj.has(e.source)) adj.set(e.source, new Set())
        if (!adj.has(e.target)) adj.set(e.target, new Set())
        adj.get(e.source)!.add(e.target)
        adj.get(e.target)!.add(e.source)

        const key1 = `${e.source}|${e.target}`
        const key2 = `${e.target}|${e.source}`
        const eId = `e_${e.source}_${e.target}`
        edgeMap.set(key1, [...(edgeMap.get(key1) || []), eId])
        edgeMap.set(key2, [...(edgeMap.get(key2) || []), eId])
      })
    }
    return { adj, edgeMap }
  }, [data])

  // Find all nodes and edges in the connected component of a selected node
  const activePath = useMemo(() => {
    if (!selectedNodeId) return null
    const visitedNodes = new Set<string>()
    const activeEdgeIds = new Set<string>()
    const queue = [selectedNodeId]
    visitedNodes.add(selectedNodeId)

    while (queue.length > 0) {
      const curr = queue.shift()!
      const neighbors = connectedMap.adj.get(curr) || new Set()
      neighbors.forEach((nbr) => {
        if (!visitedNodes.has(nbr)) {
          visitedNodes.add(nbr)
          queue.push(nbr)
        }
        const edgesFound = connectedMap.edgeMap.get(`${curr}|${nbr}`) || []
        edgesFound.forEach((eid) => activeEdgeIds.add(eid))
      })
    }

    return { nodes: visitedNodes, edges: activeEdgeIds }
  }, [selectedNodeId, connectedMap])

  // Filter raw nodes
  const filteredNodes = useMemo(() => {
    if (!data?.nodes) return []
    return data.nodes.filter((node) => {
      // Category filter
      if (categoryFilter !== 'all') {
        if (node.type === 'endpoint' && node.category !== categoryFilter) return false
      }
      // Vulnerable only filter
      if (vulnOnly) {
        if (node.type === 'endpoint') {
          const path = node.path || node.name || ''
          if (!vulnEndpointMap.has(path)) return false
        }
      }
      // Search query filter
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase()
        const matchName = (node.name || node.label || '').toLowerCase().includes(q)
        const matchPath = (node.path || '').toLowerCase().includes(q)
        if (!matchName && !matchPath) return false
      }
      return true
    })
  }, [data?.nodes, categoryFilter, vulnOnly, searchQuery, vulnEndpointMap])

  // Build XYFlow Graph nodes and edges
  useEffect(() => {
    if (!data) return

    const flagNodes = filteredNodes.filter((n) => n.type === 'flag')
    const fileNodes = filteredNodes.filter((n) => n.type === 'file')
    const endpointNodes = filteredNodes.filter((n) => n.type === 'endpoint')

    const nodeSet = new Set(filteredNodes.map((n) => n.id))

    // Layout configuration
    const flowNodes = [
      ...flagNodes.map((n, idx) => {
        const isSelected = selectedNodeId === n.id
        const inPath = activePath ? activePath.nodes.has(n.id) : true
        const opacity = activePath ? (inPath ? 1 : 0.2) : 1

        return {
          id: n.id,
          position: { x: 40, y: idx * 110 + 40 },
          data: {
            label: (
              <div className="p-3 text-left font-mono space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-[9px] uppercase px-1.5 py-0.5 rounded bg-cyan-950 text-cyan-300 border border-cyan-800 font-bold">
                    FLAG
                  </span>
                  {n.server_only && (
                    <span className="text-[8px] uppercase px-1 rounded bg-amber-950 text-amber-300 font-semibold">
                      SERVER ONLY
                    </span>
                  )}
                </div>
                <div className="font-bold text-xs text-white truncate" title={n.name || n.label}>
                  {n.name || n.label}
                </div>
                <div className="text-[9px] text-slate-400">Click to trace path</div>
              </div>
            ),
            rawNode: n,
          },
          style: {
            backgroundColor: '#042f2e',
            borderColor: isSelected ? '#38bdf8' : '#06b6d4',
            borderWidth: isSelected ? 3 : 2,
            boxShadow: isSelected ? '0 0 15px rgba(56, 189, 248, 0.5)' : 'none',
            borderRadius: 10,
            width: 260,
            opacity,
            cursor: 'pointer',
            transition: 'opacity 0.2s, box-shadow 0.2s',
          },
        }
      }),

      ...fileNodes.map((n, idx) => {
        const isSelected = selectedNodeId === n.id
        const inPath = activePath ? activePath.nodes.has(n.id) : true
        const opacity = activePath ? (inPath ? 1 : 0.2) : 1

        return {
          id: n.id,
          position: { x: 380, y: idx * 105 + 40 },
          data: {
            label: (
              <div className="p-3 text-left font-mono space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-[9px] uppercase px-1.5 py-0.5 rounded bg-indigo-950 text-indigo-300 border border-indigo-800 font-bold">
                    {n.category?.toUpperCase() || 'SOURCE FILE'}
                  </span>
                </div>
                <div className="font-bold text-xs text-white truncate" title={n.name || n.label}>
                  {n.name || n.label}
                </div>
                <div className="text-[9px] text-slate-400">AST Inspected</div>
              </div>
            ),
            rawNode: n,
          },
          style: {
            backgroundColor: '#1e1b4b',
            borderColor: isSelected ? '#a5b4fc' : '#6366f1',
            borderWidth: isSelected ? 3 : 2,
            boxShadow: isSelected ? '0 0 15px rgba(165, 180, 252, 0.5)' : 'none',
            borderRadius: 10,
            width: 270,
            opacity,
            cursor: 'pointer',
            transition: 'opacity 0.2s, box-shadow 0.2s',
          },
        }
      }),

      ...endpointNodes.map((n, idx) => {
        const path = n.path || n.name || ''
        const flaw = vulnEndpointMap.get(path)
        const isVuln = !!flaw
        const isSelected = selectedNodeId === n.id
        const inPath = activePath ? activePath.nodes.has(n.id) : true
        const opacity = activePath ? (inPath ? 1 : 0.2) : 1

        let bg = '#0f172a'
        let border = '#38bdf8'
        let catColor = 'bg-sky-950 text-sky-300 border-sky-800'

        if (n.category === 'auth') {
          bg = '#3b0764'
          border = '#a855f7'
          catColor = 'bg-purple-950 text-purple-300 border-purple-800'
        } else if (n.category === 'payment') {
          bg = '#064e3b'
          border = '#10b981'
          catColor = 'bg-emerald-950 text-emerald-300 border-emerald-800'
        } else if (n.category === 'admin') {
          bg = '#4c0519'
          border = '#f43f5e'
          catColor = 'bg-rose-950 text-rose-300 border-rose-800'
        }

        if (isVuln) {
          border = '#ef4444'
        }

        return {
          id: n.id,
          position: { x: 730, y: idx * 125 + 40 },
          data: {
            label: (
              <div className="p-3 text-left font-mono space-y-1">
                <div className="flex items-center justify-between">
                  <span className={`text-[9px] uppercase px-1.5 py-0.5 rounded border font-bold ${catColor}`}>
                    {n.category || 'ENDPOINT'}
                  </span>
                  {isVuln ? (
                    <span className="text-[8px] uppercase px-1 py-0.5 rounded bg-rose-950 text-rose-300 border border-rose-800 font-bold animate-pulse">
                      UI-HIDDEN / API-OPEN
                    </span>
                  ) : (
                    <span className="text-[8px] uppercase px-1 py-0.5 rounded bg-emerald-950 text-emerald-300 border border-emerald-800 font-semibold">
                      GUARDED
                    </span>
                  )}
                </div>
                <div className="font-bold text-xs text-white truncate" title={n.name || n.label}>
                  <span className="text-cyan-400 font-semibold mr-1">{n.method || 'GET'}</span>
                  {n.path || n.name}
                </div>
                <div className="text-[9px] text-slate-400 flex items-center justify-between">
                  <span>{n.function ? `fn: ${n.function}` : 'HTTP handler'}</span>
                  {flaw?.probe_status_code && (
                    <span className="text-amber-300 font-bold">
                      HTTP {flaw.probe_status_code}
                    </span>
                  )}
                </div>
              </div>
            ),
            rawNode: n,
            flaw,
          },
          style: {
            backgroundColor: bg,
            borderColor: isSelected ? '#ffffff' : border,
            borderWidth: isVuln || isSelected ? 3 : 2,
            boxShadow: isVuln
              ? '0 0 16px rgba(239, 68, 68, 0.6)'
              : isSelected
              ? '0 0 15px rgba(255, 255, 255, 0.5)'
              : 'none',
            borderRadius: 10,
            width: 290,
            opacity,
            cursor: 'pointer',
            transition: 'opacity 0.2s, box-shadow 0.2s',
          },
        }
      }),
    ]

    // Construct edges
    const flowEdges = (data.edges || [])
      .filter((e) => nodeSet.has(e.source) && nodeSet.has(e.target))
      .map((e) => {
        const eId = `e_${e.source}_${e.target}`
        const inPath = activePath ? activePath.edges.has(eId) : true

        // Mark UI-hidden / API-open edge red
        const targetNode = data.nodes.find((n) => n.id === e.target)
        const targetPath = targetNode?.path || targetNode?.name || ''
        const isVulnTarget = vulnEndpointMap.has(targetPath)
        const isRed = isVulnTarget && (e.relation === 'guards' || e.relation === 'controls')

        let stroke = inPath ? (isRed ? '#ef4444' : '#06b6d4') : '#334155'
        let strokeWidth = inPath ? (isRed ? 3 : 2) : 1
        let opacity = inPath ? 1 : 0.15

        return {
          id: eId,
          source: e.source,
          target: e.target,
          label: e.relation || e.label,
          animated: inPath || isRed,
          style: {
            stroke,
            strokeWidth,
            opacity,
            transition: 'opacity 0.2s, stroke 0.2s',
          },
          labelStyle: {
            fill: inPath ? (isRed ? '#fca5a5' : '#7dd3fc') : '#475569',
            fontSize: 9,
            fontFamily: 'monospace',
          },
          markerEnd: {
            type: MarkerType.ArrowClosed,
            color: isRed ? '#ef4444' : inPath ? '#06b6d4' : '#334155',
          },
        }
      })

    setNodes(flowNodes)
    setEdges(flowEdges)
  }, [data, filteredNodes, selectedNodeId, activePath, vulnEndpointMap])

  // Handle node selection
  const handleNodeClick = useCallback((_event: React.MouseEvent, node: any) => {
    setSelectedNodeId((prev) => (prev === node.id ? null : node.id))
  }, [])

  const handlePaneClick = useCallback(() => {
    setSelectedNodeId(null)
  }, [])

  const selectedNode = useMemo(() => {
    if (!selectedNodeId || !data?.nodes) return null
    return data.nodes.find((n) => n.id === selectedNodeId) || null
  }, [selectedNodeId, data?.nodes])

  const selectedNodeFlaw = useMemo(() => {
    if (!selectedNode) return null
    const path = selectedNode.path || selectedNode.name || ''
    return vulnEndpointMap.get(path) || null
  }, [selectedNode, vulnEndpointMap])

  // Connected entities for selected node
  const selectedNodeConnected = useMemo(() => {
    if (!selectedNode || !data?.edges || !data?.nodes) return { flags: [], files: [], endpoints: [] }
    const connectedIds = connectedMap.adj.get(selectedNode.id) || new Set()
    const conNodes = data.nodes.filter((n) => connectedIds.has(n.id))
    return {
      flags: conNodes.filter((n) => n.type === 'flag'),
      files: conNodes.filter((n) => n.type === 'file'),
      endpoints: conNodes.filter((n) => n.type === 'endpoint'),
    }
  }, [selectedNode, data?.edges, data?.nodes, connectedMap])

  // Raw lists for List View
  const flags = filteredNodes.filter((n) => n.type === 'flag')
  const files = filteredNodes.filter((n) => n.type === 'file')
  const endpoints = filteredNodes.filter((n) => n.type === 'endpoint')

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <ShieldAlert className="w-6 h-6 text-rose-500" />
            <span>Attack Surface & Architectural Graph</span>
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Interactive topological graph tracing Flags → Scanned Source Files → Exposed HTTP Endpoints with live network probes.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <PageHelpButton tabId="attack" />

          {/* View Mode Toggle */}
          <div className="flex bg-slate-900 border border-slate-700 rounded-lg p-0.5 text-xs">
            <button
              onClick={() => setViewMode('graph')}
              className={`px-3 py-1 rounded font-semibold transition ${
                viewMode === 'graph' ? 'bg-cyan-600 text-white shadow' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Interactive Graph
            </button>
            <button
              onClick={() => setViewMode('list')}
              className={`px-3 py-1 rounded font-semibold transition ${
                viewMode === 'list' ? 'bg-cyan-600 text-white shadow' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              List View
            </button>
          </div>

          <button
            onClick={loadAttackSurface}
            className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
            <span>Rerun Probes</span>
          </button>
        </div>
      </div>

      {/* Critical Flaws Callout (Hero Section) */}
      <div className="space-y-3">
        <h2 className="text-sm font-semibold text-rose-400 uppercase tracking-wider flex items-center space-x-1.5">
          <AlertTriangle className="w-4 h-4" />
          <span>Detected High-Risk Architectural Flaws (Live Probed)</span>
        </h2>

        {data?.critical_flaws && data.critical_flaws.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.critical_flaws.map((flaw) => (
              <div
                key={flaw.id}
                onClick={() => {
                  const epNode = data.nodes.find((n) => n.path === flaw.endpoint || n.name === flaw.endpoint)
                  if (epNode) {
                    setSelectedNodeId(epNode.id)
                    setViewMode('graph')
                  }
                }}
                className="bg-slate-900 border-2 border-rose-800/80 hover:border-rose-600 rounded-xl p-5 shadow-2xl space-y-3 cursor-pointer transition"
              >
                <div className="flex items-center justify-between">
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-rose-950 text-rose-300 border border-rose-800">
                    {flaw.severity} FLAW
                  </span>
                  <span className="text-xs font-mono text-cyan-300 bg-slate-950 px-2 py-0.5 rounded border border-slate-800">
                    Endpoint: {flaw.endpoint}
                  </span>
                </div>

                <h3 className="text-base font-bold text-white">{flaw.title}</h3>
                <p className="text-xs text-slate-300 leading-relaxed">{flaw.description}</p>

                {/* Live Probe Result Box */}
                <div className="p-2.5 bg-slate-950 rounded-lg border border-slate-800 flex items-center justify-between text-xs font-mono">
                  <span className="text-slate-400">Live Probe Result:</span>
                  <span className="px-2 py-0.5 rounded bg-rose-950/80 text-rose-300 border border-rose-700 font-bold">
                    {flaw.live_probe_status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-4 bg-emerald-950/30 border border-emerald-900 rounded-lg text-emerald-300 text-xs">
            <CheckCircle2 className="w-4 h-4 inline mr-1" />
            <span>No critical bypass flaws currently detected in live probes.</span>
          </div>
        )}
      </div>

      {/* Filter and Control Toolbar */}
      <div className="bg-slate-900 p-3.5 rounded-xl border border-slate-800 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap items-center gap-3">
          {/* Category Dropdown */}
          <div className="flex items-center space-x-1.5">
            <Filter className="w-3.5 h-3.5 text-slate-400" />
            <span className="text-slate-400 font-semibold">Category:</span>
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="px-2.5 py-1 bg-slate-950 border border-slate-700 rounded text-slate-200 focus:outline-none"
            >
              <option value="all">All Categories</option>
              <option value="auth">Auth</option>
              <option value="payment">Payment</option>
              <option value="admin">Admin</option>
              <option value="general">General</option>
            </select>
          </div>

          {/* Vulnerable Only Checkbox */}
          <label className="flex items-center space-x-2 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={vulnOnly}
              onChange={(e) => setVulnOnly(e.target.checked)}
              className="accent-rose-500 rounded"
            />
            <span className="text-slate-300 font-semibold">Show Vulnerable Paths Only</span>
          </label>
        </div>

        {/* Search Bar */}
        <div className="relative">
          <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-2" />
          <input
            type="text"
            placeholder="Search flag, file, endpoint..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-8 pr-3 py-1 bg-slate-950 border border-slate-700 rounded text-slate-200 focus:outline-none focus:border-cyan-500 w-56 text-xs"
          />
        </div>
      </div>

      {/* GRAPH VIEW */}
      {viewMode === 'graph' ? (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
          {/* Main XYFlow Canvas */}
          <div className={`${selectedNode ? 'lg:col-span-3' : 'lg:col-span-4'} h-[620px] bg-slate-950 rounded-xl border border-slate-800 relative overflow-hidden shadow-2xl`}>
            {/* Graph Tier Column Labels Overlay */}
            <div className="absolute top-2 left-0 right-0 z-10 flex justify-between px-10 pointer-events-none text-[11px] font-mono uppercase tracking-wider font-bold">
              <span className="text-cyan-400 bg-slate-950/80 px-2 py-0.5 rounded border border-cyan-900/60">
                1. Feature Flags
              </span>
              <span className="text-indigo-400 bg-slate-950/80 px-2 py-0.5 rounded border border-indigo-900/60">
                2. Scanned Source Files
              </span>
              <span className="text-rose-400 bg-slate-950/80 px-2 py-0.5 rounded border border-rose-900/60">
                3. Exposed HTTP Endpoints
              </span>
            </div>

            {/* Hint Badge */}
            <div className="absolute bottom-3 left-3 z-10 text-[10px] text-slate-400 font-mono bg-slate-900/90 px-2.5 py-1 rounded border border-slate-800">
              {selectedNodeId ? (
                <span className="text-cyan-300">
                  Tracing full path for: <strong>{selectedNode?.name || selectedNode?.label}</strong> (click canvas to reset)
                </span>
              ) : (
                <span>Click any node to trace connected path (Flags ↔ Files ↔ Endpoints)</span>
              )}
            </div>

            <ReactFlow
              nodes={nodes}
              edges={edges}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onNodeClick={handleNodeClick}
              onPaneClick={handlePaneClick}
              fitView
              minZoom={0.2}
              maxZoom={2}
            >
              <Background color="#1e293b" gap={20} />
              <Controls className="bg-slate-900 border-slate-700 text-white fill-white" />
            </ReactFlow>
          </div>

          {/* Evidence Inspector Side Panel */}
          {selectedNode && (
            <div className="bg-slate-900 border-2 border-cyan-800 rounded-xl p-4 shadow-2xl space-y-4 max-h-[620px] overflow-y-auto">
              <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded bg-cyan-950 text-cyan-300 border border-cyan-800">
                  {selectedNode.type.toUpperCase()} EVIDENCE
                </span>
                <button
                  onClick={() => setSelectedNodeId(null)}
                  className="text-slate-400 hover:text-white p-1 rounded"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div>
                <h3 className="text-base font-bold text-white font-mono break-all">
                  {selectedNode.path || selectedNode.name || selectedNode.label}
                </h3>
                <span className="text-[11px] text-slate-400">
                  Category: <strong className="text-slate-200">{selectedNode.category || 'general'}</strong>
                </span>
              </div>

              {/* Endpoint Specific Flaw / Live Probe Details */}
              {selectedNode.type === 'endpoint' && (
                <div className="space-y-3">
                  <div className="p-2.5 bg-slate-950 rounded border border-slate-800 text-xs font-mono space-y-1">
                    <div className="flex justify-between">
                      <span className="text-slate-400">Method:</span>
                      <strong className="text-cyan-400">{selectedNode.method || 'GET'}</strong>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Handler:</span>
                      <strong className="text-white">{selectedNode.function || 'handler'}</strong>
                    </div>
                    {selectedNodeFlaw && (
                      <div className="flex justify-between">
                        <span className="text-slate-400">Live Probe:</span>
                        <strong className="text-rose-400 font-bold">
                          HTTP {selectedNodeFlaw.probe_status_code || '200'} (VULNERABLE)
                        </strong>
                      </div>
                    )}
                  </div>

                  {selectedNodeFlaw ? (
                    <div className="p-3 bg-rose-950/60 border border-rose-800 rounded-lg text-xs space-y-1.5">
                      <div className="font-bold text-rose-300 flex items-center space-x-1">
                        <AlertTriangle className="w-3.5 h-3.5" />
                        <span>Architectural Flaw Detected</span>
                      </div>
                      <p className="text-slate-300 leading-relaxed text-[11px]">
                        {selectedNodeFlaw.description}
                      </p>
                      <div className="text-[10px] text-rose-200 font-mono mt-1 pt-1 border-t border-rose-900">
                        Governing Flags: {selectedNodeFlaw.guard_flags?.join(', ') || 'none'}
                      </div>
                    </div>
                  ) : (
                    <div className="p-2.5 bg-emerald-950/50 border border-emerald-800 rounded-lg text-xs text-emerald-300 flex items-center space-x-1.5">
                      <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
                      <span>Endpoint guarded properly in current configuration.</span>
                    </div>
                  )}
                </div>
              )}

              {/* Connected Relationships in Path */}
              <div className="space-y-2 pt-2 border-t border-slate-800 text-xs">
                <span className="text-[10px] uppercase font-bold text-slate-400 block">
                  Connected Entities in Path
                </span>

                {selectedNodeConnected.flags.length > 0 && (
                  <div>
                    <span className="text-cyan-400 text-[11px] font-semibold block mb-1">
                      Flags ({selectedNodeConnected.flags.length}):
                    </span>
                    <div className="space-y-1 font-mono text-[11px]">
                      {selectedNodeConnected.flags.map((f) => (
                        <div
                          key={f.id}
                          onClick={() => setSelectedNodeId(f.id)}
                          className="p-1.5 bg-slate-950 rounded border border-slate-800 hover:border-cyan-500 cursor-pointer text-slate-200"
                        >
                          {f.name}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {selectedNodeConnected.files.length > 0 && (
                  <div>
                    <span className="text-indigo-400 text-[11px] font-semibold block mb-1">
                      Source Files ({selectedNodeConnected.files.length}):
                    </span>
                    <div className="space-y-1 font-mono text-[11px]">
                      {selectedNodeConnected.files.map((file) => (
                        <div
                          key={file.id}
                          onClick={() => setSelectedNodeId(file.id)}
                          className="p-1.5 bg-slate-950 rounded border border-slate-800 hover:border-indigo-500 cursor-pointer text-slate-200"
                        >
                          {file.name}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {selectedNodeConnected.endpoints.length > 0 && (
                  <div>
                    <span className="text-rose-400 text-[11px] font-semibold block mb-1">
                      Endpoints ({selectedNodeConnected.endpoints.length}):
                    </span>
                    <div className="space-y-1 font-mono text-[11px]">
                      {selectedNodeConnected.endpoints.map((ep) => (
                        <div
                          key={ep.id}
                          onClick={() => setSelectedNodeId(ep.id)}
                          className="p-1.5 bg-slate-950 rounded border border-slate-800 hover:border-rose-500 cursor-pointer text-slate-200 flex justify-between"
                        >
                          <span>{ep.path || ep.name}</span>
                          <span className="text-cyan-400">{ep.method}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      ) : (
        /* ACCESSIBLE LIST VIEW */
        <div className="bg-slate-900 rounded-xl border border-slate-800 p-5 shadow-xl">
          <h2 className="text-sm font-semibold text-slate-300 uppercase tracking-wider mb-4">
            Three-Tier Attack Graph (Flags → Source Code → Exposed Endpoints)
          </h2>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {/* Column 1: Feature Flags */}
            <div className="space-y-3">
              <div className="text-xs font-bold uppercase text-cyan-400 flex items-center space-x-1.5 pb-2 border-b border-slate-800">
                <Layers className="w-4 h-4" />
                <span>Feature Flags ({flags.length})</span>
              </div>
              <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                {flags.map((f) => (
                  <div
                    key={f.id}
                    onClick={() => {
                      setSelectedNodeId(f.id)
                      setViewMode('graph')
                    }}
                    className="p-2.5 bg-slate-950 rounded border border-slate-800 text-xs font-mono hover:border-cyan-500 cursor-pointer transition"
                  >
                    <div className="font-semibold text-white truncate">{f.name || f.label}</div>
                    <div className="text-[10px] text-slate-500 uppercase mt-0.5">
                      {f.server_only ? 'Server-Only' : 'Client & Server'}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Column 2: Source Files */}
            <div className="space-y-3">
              <div className="text-xs font-bold uppercase text-indigo-400 flex items-center space-x-1.5 pb-2 border-b border-slate-800">
                <FileCode className="w-4 h-4" />
                <span>Scanned Source Files ({files.length})</span>
              </div>
              <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                {files.map((file) => (
                  <div
                    key={file.id}
                    onClick={() => {
                      setSelectedNodeId(file.id)
                      setViewMode('graph')
                    }}
                    className="p-2.5 bg-slate-950 rounded border border-slate-800 text-xs font-mono hover:border-indigo-500 cursor-pointer transition"
                  >
                    <div className="font-semibold text-white truncate">{file.name || file.label}</div>
                    <div className="text-[10px] text-slate-500 mt-0.5">AST Inspected</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Column 3: Exposed Endpoints */}
            <div className="space-y-3">
              <div className="text-xs font-bold uppercase text-rose-400 flex items-center space-x-1.5 pb-2 border-b border-slate-800">
                <Globe className="w-4 h-4" />
                <span>Exposed HTTP Endpoints ({endpoints.length})</span>
              </div>
              <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                {endpoints.map((ep) => {
                  const path = ep.path || ep.name || ''
                  const isVuln = vulnEndpointMap.has(path)
                  return (
                    <div
                      key={ep.id}
                      onClick={() => {
                        setSelectedNodeId(ep.id)
                        setViewMode('graph')
                      }}
                      className={`p-2.5 bg-slate-950 rounded border text-xs font-mono cursor-pointer transition ${
                        isVuln ? 'border-rose-600 bg-rose-950/30' : 'border-slate-800 hover:border-rose-500'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-white truncate">{path}</span>
                        {isVuln ? (
                          <span className="text-[9px] uppercase px-1 rounded bg-rose-950 text-rose-300 font-bold border border-rose-800">
                            VULN
                          </span>
                        ) : (
                          <span className="text-[9px] uppercase px-1 rounded bg-emerald-950 text-emerald-300 font-semibold border border-emerald-800">
                            OK
                          </span>
                        )}
                      </div>
                      <div className="text-[10px] text-slate-500 mt-0.5">
                        {ep.method || 'GET'} &middot; category: {ep.category || 'general'}
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

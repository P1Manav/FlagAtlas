import React, { useEffect, useState, useRef } from 'react'
import ForceGraph2D from 'react-force-graph-2d'
import { api } from '../api/client'
import { Globe2, RefreshCw, ZoomIn, Info } from 'lucide-react'

interface ConstellationProps {
  onSelectFlag: (flagName: string) => void
}

export const Constellation: React.FC<ConstellationProps> = ({ onSelectFlag }) => {
  const [data, setData] = useState<{ nodes: any[]; links: any[] }>({ nodes: [], links: [] })
  const [loading, setLoading] = useState(true)
  const fgRef = useRef<any>(null)

  const loadGraph = async () => {
    setLoading(true)
    try {
      const res = await api.getConstellation()
      const formattedNodes = (res.nodes || []).map((n: any) => ({
        ...n,
        id: n.id || n.name,
        name: n.name || n.id,
        val: n.importance === 'critical' ? 24 : n.importance === 'high' ? 18 : 12,
      }))
      setData({ nodes: formattedNodes, links: res.links || [] })
    } catch (err: any) {
      console.error('Failed to load constellation:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadGraph()
  }, [])

  return (
    <div className="space-y-4 flex flex-col h-[calc(100vh-12rem)]">
      {/* Header and Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-2">
            <Globe2 className="w-6 h-6 text-cyan-400" />
            <span>Topological Flag Constellation</span>
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Force-directed graph of all Flagsmith features linked by verified dependencies, AST sharing, and policy constraints.
          </p>
        </div>

        <button
          onClick={loadGraph}
          className="self-start sm:self-auto px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded border border-slate-700 flex items-center space-x-1.5 transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-cyan-400' : ''}`} />
          <span>Reset Layout</span>
        </button>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-4 bg-slate-900 p-2.5 rounded-lg border border-slate-800 text-xs">
        <span className="text-slate-400 font-semibold text-[11px] uppercase">Node Legend:</span>
        <span className="flex items-center space-x-1.5">
          <span className="w-3 h-3 rounded-full bg-emerald-500" />
          <span className="text-emerald-300">Low Risk</span>
        </span>
        <span className="flex items-center space-x-1.5">
          <span className="w-3 h-3 rounded-full bg-amber-500" />
          <span className="text-amber-300">Medium Risk</span>
        </span>
        <span className="flex items-center space-x-1.5">
          <span className="w-3 h-3 rounded-full bg-rose-500" />
          <span className="text-rose-300">Critical Risk</span>
        </span>
        <span className="flex items-center space-x-1.5">
          <span className="w-3 h-3 rounded-full border-2 border-amber-400 bg-transparent" />
          <span className="text-amber-300">Ownerless Hollow Ring</span>
        </span>
      </div>

      {/* Force Graph Container */}
      <div className="flex-1 bg-slate-950 rounded-xl border border-slate-800 overflow-hidden relative shadow-2xl">
        <ForceGraph2D
          ref={fgRef}
          graphData={data}
          nodeLabel={(node: any) => `${node.name} (${node.risk_level || 'low'})`}
          nodeCanvasObject={(node: any, ctx: CanvasRenderingContext2D, globalScale: number) => {
            const label = node.name
            const fontSize = 11 / globalScale
            ctx.font = `${fontSize}px monospace`

            // Risk color
            let color = '#10b981'
            if (node.risk_level === 'critical') color = '#f43f5e'
            else if (node.risk_level === 'high') color = '#f97316'
            else if (node.risk_level === 'medium') color = '#eab308'

            const r = (node.val || 10) / Math.sqrt(globalScale)

            // Outer ring if ownerless
            if (node.is_ownerless || (node.owners || []).length === 0) {
              ctx.beginPath()
              ctx.arc(node.x, node.y, r + 4, 0, 2 * Math.PI, false)
              ctx.strokeStyle = '#f59e0b'
              ctx.lineWidth = 2 / globalScale
              ctx.stroke()
            }

            // Node Circle
            ctx.beginPath()
            ctx.arc(node.x, node.y, r, 0, 2 * Math.PI, false)
            ctx.fillStyle = color
            ctx.fill()

            // Label text
            ctx.textAlign = 'center'
            ctx.textBaseline = 'middle'
            ctx.fillStyle = '#ffffff'
            ctx.fillText(label, node.x, node.y + r + fontSize + 2)
          }}
          onNodeClick={(node: any) => {
            if (node?.name) {
              onSelectFlag(node.name)
            }
          }}
          linkColor={() => '#475569'}
          linkWidth={1.5}
          backgroundColor="#020617"
        />
      </div>
    </div>
  )
}

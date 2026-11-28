import React, { useEffect, useRef, useState, useCallback } from "react";
import mermaid from "mermaid";
import {
  Copy,
  Check,
  Download,
  ZoomIn,
  ZoomOut,
  Maximize2,
  Search,
  FileCode,
  ShieldAlert,
} from "lucide-react";
import { GlassPanel } from "./index";

// Initialize mermaid once with strict security and custom dark cartographic theme
mermaid.initialize({
  startOnLoad: false,
  securityLevel: "strict",
  theme: "base",
  themeVariables: {
    darkMode: true,
    background: "#06080F",
    mainBkg: "#0B1020",
    nodeBorder: "#38BDF8",
    textColor: "#EAF0FF",
    lineColor: "#64748B",
    primaryColor: "#0B1020",
    primaryTextColor: "#EAF0FF",
    primaryBorderColor: "#38BDF8",
    secondaryColor: "#111833",
    secondaryTextColor: "#EAF0FF",
    secondaryBorderColor: "#E8B04B",
    tertiaryColor: "#06080F",
    tertiaryTextColor: "#8FA0C4",
    tertiaryBorderColor: "rgba(255,255,255,0.1)",
    fontFamily: "'Inter Variable', system-ui, sans-serif",
    fontSize: "13px",
  },
  flowchart: {
    curve: "basis",
    htmlLabels: true,
    padding: 18,
    nodeSpacing: 50,
    rankSpacing: 60,
  },
});

interface MermaidViewerProps {
  code: string;
  nodeIndex?: Record<string, any>;
  onNodeClick?: (nodeId: string, nodeData: any) => void;
  statusCounts?: { active?: number; blocked?: number; vulnerable?: number; critical?: number };
  className?: string;
  title?: string;
}

export const MermaidViewer: React.FC<MermaidViewerProps> = ({
  code,
  nodeIndex = {},
  onNodeClick,
  statusCounts,
  className = "",
  title,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const svgWrapperRef = useRef<HTMLDivElement>(null);
  const [svgHtml, setSvgHtml] = useState<string>("");
  const [copied, setCopied] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const [renderError, setRenderError] = useState<string | null>(null);

  // Render mermaid code to SVG
  useEffect(() => {
    let isMounted = true;
    const renderDiagram = async () => {
      if (!code.trim()) return;
      try {
        setRenderError(null);
        const uniqueId = `mmd-${Math.random().toString(36).substring(2, 9)}`;
        const { svg } = await mermaid.render(uniqueId, code);
        if (isMounted) {
          setSvgHtml(svg);
        }
      } catch (err: any) {
        console.error("Mermaid render error:", err);
        if (isMounted) {
          setRenderError(err?.message || "Failed to render diagram");
        }
      }
    };

    renderDiagram();
    return () => {
      isMounted = false;
    };
  }, [code]);

  // Attach safe click listeners to SVG nodes after render
  useEffect(() => {
    if (!svgWrapperRef.current || !onNodeClick) return;

    const el = svgWrapperRef.current;
    const nodes = el.querySelectorAll(".node");

    const handleClick = (e: Event) => {
      const target = (e.currentTarget as HTMLElement).closest(".node") as HTMLElement | null;
      if (!target) return;

      const rawId = target.id || target.getAttribute("data-id") || "";
      // Strip mermaid unique prefixes if present
      const cleanId = rawId.replace(/^flowchart-/, "").replace(/-\d+$/, "");

      const data = nodeIndex[cleanId] || nodeIndex[rawId] || { id: cleanId };
      onNodeClick(cleanId, data);
    };

    nodes.forEach((n) => {
      (n as HTMLElement).style.cursor = "pointer";
      n.addEventListener("click", handleClick);
    });

    return () => {
      nodes.forEach((n) => n.removeEventListener("click", handleClick));
    };
  }, [svgHtml, nodeIndex, onNodeClick]);

  // Search-to-highlight
  useEffect(() => {
    if (!svgWrapperRef.current) return;
    const el = svgWrapperRef.current;
    const nodes = el.querySelectorAll(".node");

    if (!searchTerm.trim()) {
      nodes.forEach((n) => {
        (n as HTMLElement).style.opacity = "1";
        (n as HTMLElement).style.filter = "none";
      });
      return;
    }

    const term = searchTerm.toLowerCase();
    nodes.forEach((n) => {
      const text = (n.textContent || "").toLowerCase();
      const nodeEl = n as HTMLElement;
      if (text.includes(term)) {
        nodeEl.style.opacity = "1";
        nodeEl.style.filter = "drop-shadow(0 0 8px rgba(232, 176, 75, 0.8))";
      } else {
        nodeEl.style.opacity = "0.2";
        nodeEl.style.filter = "none";
      }
    });
  }, [searchTerm, svgHtml]);

  // Pan & Zoom handlers
  const handleMouseDown = (e: React.MouseEvent) => {
    if (e.button !== 0) return; // Left click only
    setIsDragging(true);
    setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging) return;
    setPan({
      x: e.clientX - dragStart.x,
      y: e.clientY - dragStart.y,
    });
  };

  const handleMouseUp = () => {
    setIsDragging(false);
  };

  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    setZoom((prev) => Math.min(Math.max(0.4, prev * factor), 3.0));
  };

  const handleReset = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setSearchTerm("");
  };

  const handleCopyCode = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // fallback
    }
  };

  const handleDownloadSvg = () => {
    const blob = new Blob([svgHtml], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `flagatlas-diagram-${Date.now()}.svg`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadPng = () => {
    if (!svgWrapperRef.current) return;
    const svgEl = svgWrapperRef.current.querySelector("svg");
    if (!svgEl) return;

    const svgData = new XMLSerializer().serializeToString(svgEl);
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const img = new Image();
    const svgBlob = new Blob([svgData], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(svgBlob);

    img.onload = () => {
      canvas.width = (svgEl.clientWidth || 1600) * 2;
      canvas.height = (svgEl.clientHeight || 1000) * 2;
      ctx.fillStyle = "#06080F";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);

      const a = document.createElement("a");
      a.href = canvas.toDataURL("image/png");
      a.download = `flagatlas-diagram-${Date.now()}.png`;
      a.click();
    };
    img.src = url;
  };

  return (
    <GlassPanel className={`relative overflow-hidden flex flex-col ${className}`}>
      {/* Top Controls Bar */}
      <div className="flex flex-wrap items-center justify-between p-3.5 border-b border-white/8 bg-[#06080F]/80 gap-3">
        {/* Left: Title & Status Ribbon */}
        <div className="flex items-center gap-3">
          {title && (
            <span className="text-xs font-mono font-semibold text-[#EAF0FF] uppercase tracking-wider">
              {title}
            </span>
          )}

          {statusCounts && (
            <div className="flex items-center gap-2 text-[11px] font-mono">
              {statusCounts.active !== undefined && (
                <span className="px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                  {statusCounts.active} Active
                </span>
              )}
              {statusCounts.blocked !== undefined && (
                <span className="px-2 py-0.5 rounded bg-amber-500/10 text-amber-400 border border-amber-500/20">
                  {statusCounts.blocked} Blocked
                </span>
              )}
              {statusCounts.vulnerable !== undefined && statusCounts.vulnerable > 0 && (
                <span className="px-2 py-0.5 rounded bg-pink-500/15 text-pink-400 border border-pink-500/40 animate-pulse flex items-center gap-1">
                  <ShieldAlert className="w-3 h-3" />
                  {statusCounts.vulnerable} Vulnerable Path
                </span>
              )}
            </div>
          )}
        </div>

        {/* Right: Search, Zoom, Export Actions */}
        <div className="flex items-center gap-2">
          {/* Search to Highlight */}
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Highlight node..."
              className="pl-8 pr-2.5 py-1 text-xs font-mono bg-[#0B1020] border border-white/10 rounded-lg text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-amber-500/50 w-36 sm:w-44"
            />
          </div>

          {/* Zoom Buttons */}
          <div className="flex items-center rounded-lg bg-[#0B1020] border border-white/10 p-0.5">
            <button
              type="button"
              onClick={() => setZoom((z) => Math.min(z + 0.15, 3.0))}
              title="Zoom In"
              className="p-1 hover:bg-white/10 text-slate-300 rounded"
            >
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
            <span className="text-[10px] font-mono px-1.5 text-slate-400 select-none">
              {Math.round(zoom * 100)}%
            </span>
            <button
              type="button"
              onClick={() => setZoom((z) => Math.max(z - 0.15, 0.4))}
              title="Zoom Out"
              className="p-1 hover:bg-white/10 text-slate-300 rounded"
            >
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={handleReset}
              title="Reset Zoom & Pan"
              className="p-1 hover:bg-white/10 text-slate-300 rounded ml-0.5"
            >
              <Maximize2 className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Copy Mermaid Code */}
          <button
            type="button"
            onClick={handleCopyCode}
            title="Copy Mermaid Code"
            className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#0B1020] hover:bg-[#111833] border border-white/10 text-xs font-mono text-slate-300 transition-colors"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            <span className="hidden md:inline">{copied ? "Copied" : "Copy Code"}</span>
          </button>

          {/* Download Menu */}
          <button
            type="button"
            onClick={handleDownloadSvg}
            title="Download Vector SVG"
            className="p-1.5 rounded-lg bg-[#0B1020] hover:bg-[#111833] border border-white/10 text-slate-300 transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Main Diagram Canvas */}
      <div
        ref={containerRef}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onWheel={handleWheel}
        className={`relative flex-1 min-h-[460px] p-6 flex items-center justify-center overflow-hidden bg-graticule cursor-grab active:cursor-grabbing select-none`}
      >
        {renderError ? (
          <div className="text-center p-8 text-rose-400 font-mono text-xs max-w-lg">
            <p className="font-semibold mb-2">Diagram Rendering Notice</p>
            <p className="opacity-80">{renderError}</p>
          </div>
        ) : (
          <div
            ref={svgWrapperRef}
            data-testid="mermaid-svg-wrapper"
            style={{
              transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
              transformOrigin: "center center",
              transition: isDragging ? "none" : "transform 0.15s ease-out",
            }}
            dangerouslySetInnerHTML={{ __html: svgHtml }}
            className="mermaid-svg-wrapper w-full flex items-center justify-center [&_svg]:max-w-none [&_svg]:h-auto [&_.node_polygon]:transition-all [&_.node_rect]:transition-all [&_.node_path]:transition-all"
          />
        )}

        {/* Subtle Canvas Hint */}
        <div className="absolute bottom-3 left-4 text-[10px] font-mono text-slate-500 pointer-events-none">
          Drag to pan • Scroll to zoom • Click node for dossier
        </div>
      </div>
    </GlassPanel>
  );
};

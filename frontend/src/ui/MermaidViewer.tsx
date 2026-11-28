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
  RotateCcw,
  Play,
  X,
  Sparkles,
} from "lucide-react";
import { GlassPanel } from "./index";

// Initialize mermaid with strict security and custom dark cartographic palette
mermaid.initialize({
  startOnLoad: false,
  securityLevel: "strict",
  theme: "base",
  themeVariables: {
    darkMode: true,
    background: "#130031",
    mainBkg: "#1F044D",
    nodeBorder: "#CCFFFF",
    textColor: "#F8FAFC",
    lineColor: "#CCFFFF",
    primaryColor: "#1F044D",
    primaryTextColor: "#F8FAFC",
    primaryBorderColor: "#CCFFFF",
    secondaryColor: "#2E0973",
    secondaryTextColor: "#CCFFFF",
    secondaryBorderColor: "#99FFFF",
    tertiaryColor: "#130031",
    tertiaryTextColor: "#8FA0C4",
    tertiaryBorderColor: "rgba(204,255,255,0.25)",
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

  // Editable Mermaid Environment State (Resets on reload)
  const [isEditorOpen, setIsEditorOpen] = useState(false);
  const [currentCode, setCurrentCode] = useState(code);
  const [editorError, setEditorError] = useState<string | null>(null);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  // Synchronize when the generated code prop changes from parent
  useEffect(() => {
    setCurrentCode(code);
    setEditorError(null);
  }, [code]);

  // Render currentCode to SVG
  const renderDiagram = useCallback(async (codeToRender: string) => {
    if (!codeToRender.trim()) return;
    try {
      setRenderError(null);
      setEditorError(null);
      const uniqueId = `mmd-${Math.random().toString(36).substring(2, 9)}`;
      const { svg } = await mermaid.render(uniqueId, codeToRender);
      setSvgHtml(svg);
    } catch (err: any) {
      console.error("Mermaid render error:", err);
      const msg = err?.message || "Failed to parse or render Mermaid syntax";
      setRenderError(msg);
      setEditorError(msg);
    }
  }, []);

  useEffect(() => {
    let isMounted = true;
    renderDiagram(currentCode).catch((err) => {
      if (isMounted) console.error(err);
    });
    return () => {
      isMounted = false;
    };
  }, [currentCode, renderDiagram]);

  // Attach safe, high-fidelity click listeners to SVG nodes
  useEffect(() => {
    if (!svgWrapperRef.current) return;

    const el = svgWrapperRef.current;
    const nodes = el.querySelectorAll(".node");

    const handleClick = (e: Event) => {
      e.stopPropagation();
      const nodeEl = (e.currentTarget as HTMLElement).closest(".node") as HTMLElement | null;
      if (!nodeEl) return;

      const rawId = nodeEl.id || nodeEl.getAttribute("data-id") || "";
      // Strip mermaid unique prefixes: e.g. "flowchart-route_products-14" or "mermaid-1700-flowchart-route_products-0"
      const cleanId = rawId
        .replace(/^mermaid-[a-z0-9]+-/, "")
        .replace(/^(flowchart|subGraph)-/, "")
        .replace(/-\d+$/, "");

      // Robust matching against nodeIndex
      let matchedData = nodeIndex[cleanId] || nodeIndex[rawId];
      if (!matchedData) {
        // Fallback: search nodeIndex for key in rawId or label match
        const foundKey = Object.keys(nodeIndex).find(
          (k) => rawId.includes(k) || cleanId === k || (nodeEl.textContent && nodeEl.textContent.includes(k))
        );
        if (foundKey) {
          matchedData = nodeIndex[foundKey];
        } else {
          matchedData = { id: cleanId, label: nodeEl.textContent?.trim() || cleanId };
        }
      }

      setSelectedNodeId(cleanId);

      // Visual highlight on selected node
      nodes.forEach((n) => {
        (n as HTMLElement).style.outline = "none";
        (n as HTMLElement).style.filter = "none";
      });
      nodeEl.style.outline = "2px solid #FFB686";
      nodeEl.style.outlineOffset = "3px";
      nodeEl.style.filter = "drop-shadow(0 0 12px rgba(64, 153, 255, 0.8))";

      if (onNodeClick) {
        onNodeClick(cleanId, matchedData);
      }
    };

    nodes.forEach((n) => {
      const nodeEl = n as HTMLElement;
      nodeEl.style.cursor = "pointer";
      nodeEl.setAttribute("tabindex", "0");
      nodeEl.setAttribute("role", "button");
      nodeEl.title = "Click to inspect node details";
      nodeEl.addEventListener("click", handleClick);
    });

    return () => {
      nodes.forEach((n) => n.removeEventListener("click", handleClick));
    };
  }, [svgHtml, nodeIndex, onNodeClick]);

  // Search-to-highlight filter
  useEffect(() => {
    if (!svgWrapperRef.current) return;
    const el = svgWrapperRef.current;
    const nodes = el.querySelectorAll(".node");

    if (!searchTerm.trim()) {
      nodes.forEach((n) => {
        const nodeEl = n as HTMLElement;
        nodeEl.style.opacity = "1";
        if (nodeEl.id && !nodeEl.id.includes(selectedNodeId || "___none___")) {
          nodeEl.style.filter = "none";
        }
      });
      return;
    }

    const term = searchTerm.toLowerCase();
    nodes.forEach((n) => {
      const text = (n.textContent || "").toLowerCase();
      const nodeEl = n as HTMLElement;
      if (text.includes(term)) {
        nodeEl.style.opacity = "1";
        nodeEl.style.filter = "drop-shadow(0 0 10px rgba(255, 182, 134, 0.9))";
      } else {
        nodeEl.style.opacity = "0.2";
        nodeEl.style.filter = "none";
      }
    });
  }, [searchTerm, svgHtml, selectedNodeId]);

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
    setZoom((prev) => Math.min(Math.max(0.3, prev * factor), 3.0));
  };

  const handleReset = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
    setSearchTerm("");
    setSelectedNodeId(null);
  };

  const handleResetToGenerated = () => {
    setCurrentCode(code);
    setEditorError(null);
    renderDiagram(code);
  };

  const handleApplyEditorCode = () => {
    renderDiagram(currentCode);
  };

  const handleCopyCode = async () => {
    try {
      await navigator.clipboard.writeText(currentCode);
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
      ctx.fillStyle = "#130031";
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
      <div className="flex flex-wrap items-center justify-between p-3.5 border-b border-[#CCFFFF]/15 bg-[#130031]/90 gap-3">
        {/* Left: Title & Status Ribbon */}
        <div className="flex items-center gap-3">
          {title && (
            <span className="text-xs font-mono font-semibold text-[#F0F6FF] uppercase tracking-wider flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-[#CCFFFF]" />
              <span>{title}</span>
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
                <span className="px-2 py-0.5 rounded bg-amber-500/10 text-[#FFB686] border border-amber-500/20">
                  {statusCounts.blocked} Blocked
                </span>
              )}
              {statusCounts.vulnerable !== undefined && statusCounts.vulnerable > 0 && (
                <span className="px-2 py-0.5 rounded bg-pink-500/15 text-pink-400 border border-pink-500/40 animate-pulse flex items-center gap-1">
                  <ShieldAlert className="w-3 h-3" />
                  {statusCounts.vulnerable} Vulnerable
                </span>
              )}
            </div>
          )}
        </div>

        {/* Right: Actions, Editor Toggle, Search, Zoom, Export */}
        <div className="flex items-center gap-2">
          {/* Search to Highlight */}
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#CCFFFF] absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Highlight node..."
              className="pl-8 pr-2.5 py-1 text-xs font-mono bg-[#1F044D] border border-[#CCFFFF]/25 rounded-lg text-[#F8FAFC] placeholder:text-slate-500 focus:outline-none focus:border-[#CCFFFF] w-32 sm:w-40"
            />
          </div>

          {/* Zoom Buttons */}
          <div className="flex items-center rounded-lg bg-[#1F044D] border border-[#CCFFFF]/25 p-0.5">
            <button
              type="button"
              onClick={() => setZoom((z) => Math.min(z + 0.15, 3.0))}
              title="Zoom In"
              className="p-1 hover:bg-white/10 text-slate-300 rounded"
            >
              <ZoomIn className="w-3.5 h-3.5 text-[#CCFFFF]" />
            </button>
            <span className="text-[10px] font-mono px-1.5 text-[#CCFFFF] select-none">
              {Math.round(zoom * 100)}%
            </span>
            <button
              type="button"
              onClick={() => setZoom((z) => Math.max(z - 0.15, 0.3))}
              title="Zoom Out"
              className="p-1 hover:bg-white/10 text-slate-300 rounded"
            >
              <ZoomOut className="w-3.5 h-3.5 text-[#CCFFFF]" />
            </button>
            <button
              type="button"
              onClick={handleReset}
              title="Reset Zoom & Pan"
              className="p-1 hover:bg-white/10 text-slate-300 rounded ml-0.5"
            >
              <Maximize2 className="w-3.5 h-3.5 text-[#CCFFFF]" />
            </button>
          </div>

          {/* Toggle Interactive Mermaid Editor */}
          <button
            type="button"
            onClick={() => setIsEditorOpen(!isEditorOpen)}
            title="Open Interactive Mermaid Code Editor"
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-mono transition-all ${
              isEditorOpen
                ? "bg-[#2E0973] text-[#CCFFFF] border border-[#CCFFFF]/60 shadow-[0_0_10px_rgba(204,255,255,0.25)] font-semibold"
                : "bg-[#1F044D] hover:bg-[#2E0973] text-slate-300 hover:text-white border border-[#CCFFFF]/25"
            }`}
          >
            <FileCode className="w-3.5 h-3.5 text-[#CCFFFF]" />
            <span className="hidden sm:inline">Editor</span>
          </button>

          {/* Copy Code Button */}
          <button
            type="button"
            onClick={handleCopyCode}
            title="Copy Mermaid Code"
            className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#1F044D] hover:bg-[#2E0973] border border-white/10 text-xs font-mono text-slate-300 transition-colors"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            <span className="hidden md:inline">{copied ? "Copied" : "Copy"}</span>
          </button>

          {/* Download Vector SVG */}
          <button
            type="button"
            onClick={handleDownloadSvg}
            title="Download Vector SVG"
            className="p-1.5 rounded-lg bg-[#1F044D] hover:bg-[#2E0973] border border-white/10 text-slate-300 transition-colors"
          >
            <Download className="w-3.5 h-3.5 text-[#CCFFFF]" />
          </button>

          {/* Download Raster PNG */}
          <button
            type="button"
            onClick={handleDownloadPng}
            title="Download High-Res PNG Image"
            className="px-2 py-1 rounded-lg bg-[#1F044D] hover:bg-[#2E0973] border border-white/10 text-[10px] font-mono text-[#CCFFFF] transition-colors"
          >
            PNG
          </button>
        </div>
      </div>

      {/* Interactive Mermaid Code Editor Environment Panel */}
      {isEditorOpen && (
        <div className="border-b border-[#CCFFFF]/25 bg-[#1F044D]/90 p-3 animate-in slide-in-from-top-2 duration-150">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono text-[#CCFFFF] font-semibold flex items-center gap-1.5">
                <FileCode className="w-4 h-4 text-[#CCFFFF]" />
                <span>Interactive Mermaid Environment</span>
              </span>
              <span className="text-[10px] font-mono text-slate-400">
                (Edits reset on reload)
              </span>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleResetToGenerated}
                title="Reset code to original generated diagram"
                className="flex items-center gap-1 px-2 py-1 rounded-lg bg-[#130031] hover:bg-[#2E0973] border border-[#CCFFFF]/30 text-[#CCFFFF] text-xs font-mono transition-colors"
              >
                <RotateCcw className="w-3 h-3" />
                <span>Reset to Generated</span>
              </button>

              <button
                type="button"
                onClick={handleApplyEditorCode}
                title="Apply changes and re-render diagram"
                className="btn-3d-primary flex items-center gap-1.5 px-3 py-1 rounded-lg text-white font-semibold text-xs font-mono transition-all"
              >
                <Play className="w-3 h-3 fill-current" />
                <span>Apply & Render</span>
              </button>

              <button
                type="button"
                onClick={() => setIsEditorOpen(false)}
                title="Close Editor Panel"
                className="p-1 rounded-lg hover:bg-white/10 text-slate-400 hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          <textarea
            value={currentCode}
            onChange={(e) => setCurrentCode(e.target.value)}
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
                e.preventDefault();
                handleApplyEditorCode();
              }
            }}
            rows={8}
            spellCheck={false}
            placeholder="Type or edit Mermaid syntax here..."
            className="w-full p-2.5 rounded-xl bg-[#130031] border border-[#CCFFFF]/30 text-[#CCFFFF] font-mono text-xs focus:outline-none focus:border-[#CCFFFF] focus:ring-1 focus:ring-[#CCFFFF] transition-all resize-y"
          />

          {editorError && (
            <div className="mt-2 p-2 rounded-lg bg-rose-950/40 border border-rose-800 text-rose-300 font-mono text-[11px] flex items-start gap-2">
              <ShieldAlert className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
              <div>
                <p className="font-semibold">Syntax Parse Error:</p>
                <p className="opacity-90">{editorError}</p>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Main Diagram Canvas */}
      <div
        ref={containerRef}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onWheel={handleWheel}
        className="relative flex-1 min-h-[480px] p-6 flex items-center justify-center overflow-hidden bg-graticule cursor-grab active:cursor-grabbing select-none"
      >
        {renderError && !svgHtml ? (
          <div className="text-center p-8 text-rose-400 font-mono text-xs max-w-lg bg-[#1F044D] border border-rose-800/40 rounded-2xl p-6">
            <ShieldAlert className="w-8 h-8 text-rose-400 mx-auto mb-2" />
            <p className="font-semibold mb-2">Diagram Rendering Notice</p>
            <p className="opacity-80 text-[11px] mb-4">{renderError}</p>
            <button
              type="button"
              onClick={handleResetToGenerated}
              className="btn-3d-action px-3 py-1.5 rounded-lg text-[#0A001F] text-xs font-mono font-bold"
            >
              Restore Original Diagram
            </button>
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
            className="mermaid-svg-wrapper w-full flex items-center justify-center [&_svg]:max-w-none [&_svg]:h-auto [&_.node]:cursor-pointer [&_.node_polygon]:transition-all [&_.node_rect]:transition-all [&_.node_path]:transition-all [&_.node:hover]:filter-[drop-shadow(0_0_8px_#CCFFFF)]"
          />
        )}

        {/* Subtle Canvas Hint */}
        <div className="absolute bottom-3 left-4 text-[10px] font-mono text-slate-500 pointer-events-none flex items-center gap-2">
          <span>Click any node to inspect & simulate</span>
          <span>•</span>
          <span>Drag to pan</span>
          <span>•</span>
          <span>Scroll to zoom</span>
        </div>
      </div>
    </GlassPanel>
  );
};

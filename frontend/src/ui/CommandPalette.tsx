import React, { useEffect, useState } from "react";
import { Command } from "cmdk";
import {
  Search,
  Compass,
  Layers,
  ShieldAlert,
  GitBranch,
  Network,
  Clock,
  Radio,
  FileCheck,
  Bot,
  Activity,
  Key,
  Users,
  FlaskConical,
  RotateCw,
  Sliders,
} from "lucide-react";

interface CommandPaletteProps {
  isOpen: boolean;
  onClose: () => void;
  onNavigate: (tabId: string) => void;
  onOpenFlag?: (flagName: string) => void;
  onTriggerSync?: () => void;
  onOpenActionDrawer?: () => void;
  flags?: Array<{ name: string; enabled?: boolean; description?: string }>;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  isOpen,
  onClose,
  onNavigate,
  onOpenFlag,
  onTriggerSync,
  onOpenActionDrawer,
  flags = [],
}) => {
  const [search, setSearch] = useState("");

  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        if (isOpen) onClose();
        else {
          setSearch("");
          // Open handled by parent or toggle
        }
      }
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };

    document.addEventListener("keydown", down);
    return () => document.removeEventListener("keydown", down);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-24 px-4 bg-black/70 backdrop-blur-md">
      <div className="fixed inset-0" onClick={onClose} aria-hidden="true" />
      <div className="relative w-full max-w-2xl rounded-2xl glass-panel-elevated border border-[#CCFFFF]/30 overflow-hidden shadow-2xl z-10 animate-in fade-in-0 zoom-in-95 duration-150">
        <Command
          className="w-full bg-transparent text-[#EAF0FF] font-sans"
          loop
        >
          <div className="flex items-center px-4 py-3.5 border-b border-white/10 gap-3">
            <Search className="w-5 h-5 text-[#CCFFFF]" />
            <Command.Input
              value={search}
              onValueChange={setSearch}
              placeholder="Search views, flags, actions, or tools... (Esc to exit)"
              className="w-full bg-transparent text-sm text-[#F8FAFC] placeholder:text-slate-500 focus:outline-none font-sans"
              autoFocus
            />
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-white/10 text-[#CCFFFF] border border-[#CCFFFF]/20">
              ESC
            </span>
          </div>

          <Command.List className="max-h-96 overflow-y-auto p-2 space-y-2">
            <Command.Empty className="py-8 text-center text-xs text-slate-400 font-mono">
              No matching destinations or flags found.
            </Command.Empty>

            {/* Quick Actions */}
            <Command.Group heading="Quick Actions" className="text-[10px] font-mono text-[#CCFFFF] px-2 py-1 uppercase tracking-wider">
              {onTriggerSync && (
                <Command.Item
                  onSelect={() => {
                    onTriggerSync();
                    onClose();
                  }}
                  className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-[#CCFFFF] transition-colors"
                >
                  <RotateCw className="w-4 h-4 text-[#CCFFFF]" />
                  <span>Sync Flagsmith State</span>
                  <span className="ml-auto text-[10px] font-mono text-slate-500">Live Snapshot</span>
                </Command.Item>
              )}
              {onOpenActionDrawer && (
                <Command.Item
                  onSelect={() => {
                    onOpenActionDrawer();
                    onClose();
                  }}
                  className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-[#CCFFFF] transition-colors"
                >
                  <Sliders className="w-4 h-4 text-[#CCFFFF]" />
                  <span>Open Safe Action Drawer</span>
                  <span className="ml-auto text-[10px] font-mono text-slate-500">Preview & Apply</span>
                </Command.Item>
              )}
            </Command.Group>

            {/* Navigation Groups */}
            <Command.Group heading="Views & Tools" className="text-[10px] font-mono text-[#8FA0C4] px-2 py-1 uppercase tracking-wider">
              <Command.Item
                onSelect={() => {
                  onNavigate("start");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <Compass className="w-4 h-4 text-[#E8B04B]" />
                <span>Start Here / Cinematic Landing</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("inventory");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <Layers className="w-4 h-4 text-cyan-400" />
                <span>Flag Inventory & Dossiers</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("flow");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <GitBranch className="w-4 h-4 text-emerald-400" />
                <span>Flow Routes & Route Gates</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("attack");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <ShieldAlert className="w-4 h-4 text-pink-400" />
                <span>Attack Surface Topology</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("constellation");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <Network className="w-4 h-4 text-indigo-400" />
                <span>Constellation Map (2D/3D)</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("timeline");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <Clock className="w-4 h-4 text-amber-400" />
                <span>Change Timeline & SHA-256 Ledger</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("leaks");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <Radio className="w-4 h-4 text-rose-400" />
                <span>Leak Radar & Exposure Map</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("policy");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <FileCheck className="w-4 h-4 text-sky-400" />
                <span>Policy Violation Board</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("ai");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <Bot className="w-4 h-4 text-purple-400" />
                <span>AI Copilot (Local Ollama)</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("incidents");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <Activity className="w-4 h-4 text-red-400" />
                <span>Incidents & Correlation</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("access");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <Key className="w-4 h-4 text-yellow-400" />
                <span>Access & Key Graph</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("targeting");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <Users className="w-4 h-4 text-teal-400" />
                <span>Targeting & Audience</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("lab");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
              >
                <FlaskConical className="w-4 h-4 text-lime-400" />
                <span>Component Preview & Lab</span>
              </Command.Item>
            </Command.Group>

            {/* Flags in Inventory */}
            {flags.length > 0 && (
              <Command.Group heading="Flags (Open Dossier)" className="text-[10px] font-mono text-[#8FA0C4] px-2 py-1 uppercase tracking-wider">
                {flags.map((flag) => (
                  <Command.Item
                    key={flag.name}
                    value={flag.name}
                    onSelect={() => {
                      if (onOpenFlag) onOpenFlag(flag.name);
                      else onNavigate("inventory");
                      onClose();
                    }}
                    className="flex items-center gap-3 px-3 py-2 rounded-xl text-xs hover:bg-[#2E0973] cursor-pointer text-slate-200 hover:text-white transition-colors"
                  >
                    <span className="font-mono text-cyan-300">{flag.name}</span>
                    {flag.description && (
                      <span className="text-[11px] text-slate-400 truncate max-w-xs">
                        {flag.description}
                      </span>
                    )}
                    <span
                      className={`ml-auto px-1.5 py-0.5 rounded text-[10px] font-mono ${
                        flag.enabled
                          ? "bg-emerald-500/10 text-emerald-300"
                          : "bg-slate-800 text-slate-400"
                      }`}
                    >
                      {flag.enabled ? "ACTIVE" : "OFF"}
                    </span>
                  </Command.Item>
                ))}
              </Command.Group>
            )}
          </Command.List>

          <div className="px-4 py-2 bg-[#130031]/60 border-t border-white/5 flex items-center justify-between text-[11px] text-slate-500 font-mono">
            <span>Navigation: ↑ ↓ Enter</span>
            <span>FlagAtlas v6 Control Plane</span>
          </div>
        </Command>
      </div>
    </div>
  );
};

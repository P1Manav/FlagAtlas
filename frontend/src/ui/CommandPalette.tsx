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
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-24 px-4 bg-black/70">
      <div className="fixed inset-0" onClick={onClose} aria-hidden="true" />
      <div className="relative w-full max-w-2xl rounded-xl glass-panel-elevated border border-white/12 overflow-hidden z-10">
        <Command
          className="w-full bg-transparent text-[#EEF0F5] font-sans"
          loop
        >
          <div className="flex items-center px-4 py-3.5 border-b border-white/8 gap-3">
            <Search className="w-4 h-4 text-[#A3A9B8]" />
            <Command.Input
              value={search}
              onValueChange={setSearch}
              placeholder="Search views, flags, or actions"
              className="w-full bg-transparent text-sm text-[#EEF0F5] placeholder:text-[#7A8296] focus:outline-none font-sans"
              autoFocus
            />
            <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-white/6 text-[#A3A9B8] border border-white/10">
              ESC
            </span>
          </div>

          <Command.List className="max-h-96 overflow-y-auto p-2 space-y-2">
            <Command.Empty className="py-8 text-center text-xs text-[#7A8296] font-mono">
              No matching destinations or flags found.
            </Command.Empty>

            {/* Quick Actions */}
            <Command.Group heading="Quick actions" className="text-xs font-mono text-[#7A8296] px-2 py-1">
              {onTriggerSync && (
                <Command.Item
                  onSelect={() => {
                    onTriggerSync();
                    onClose();
                  }}
                  className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
                >
                  <RotateCw className="w-4 h-4 text-[#2DD4BF]" />
                  <span>Sync Flagsmith State</span>
                  <span className="ml-auto text-[11px] font-mono text-[#7A8296]">Live Snapshot</span>
                </Command.Item>
              )}
              {onOpenActionDrawer && (
                <Command.Item
                  onSelect={() => {
                    onOpenActionDrawer();
                    onClose();
                  }}
                  className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
                >
                  <Sliders className="w-4 h-4 text-[#2DD4BF]" />
                  <span>Open Safe Action Drawer</span>
                  <span className="ml-auto text-[11px] font-mono text-[#7A8296]">Preview &amp; Apply</span>
                </Command.Item>
              )}
            </Command.Group>

            {/* Navigation Groups */}
            <Command.Group heading="Views and tools" className="text-xs font-mono text-[#7A8296] px-2 py-1">
              <Command.Item
                onSelect={() => {
                  onNavigate("start");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <Compass className="w-4 h-4 text-[#A3A9B8]" />
                <span>Start Here / Overview</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("inventory");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <Layers className="w-4 h-4 text-[#A3A9B8]" />
                <span>Flag Inventory &amp; Dossiers</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("flow");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <GitBranch className="w-4 h-4 text-[#A3A9B8]" />
                <span>Flow Routes &amp; Route Gates</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("attack");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <ShieldAlert className="w-4 h-4 text-[#A3A9B8]" />
                <span>Attack Surface Topology</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("constellation");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <Network className="w-4 h-4 text-[#A3A9B8]" />
                <span>Constellation Map (2D/3D)</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("timeline");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <Clock className="w-4 h-4 text-[#A3A9B8]" />
                <span>Change Timeline &amp; SHA-256 Ledger</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("leaks");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <Radio className="w-4 h-4 text-[#A3A9B8]" />
                <span>Leak Radar &amp; Exposure Map</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("policy");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <FileCheck className="w-4 h-4 text-[#A3A9B8]" />
                <span>Policy Violation Board</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("ai");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <Bot className="w-4 h-4 text-[#A3A9B8]" />
                <span>AI Copilot (Local Ollama)</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("incidents");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <Activity className="w-4 h-4 text-[#A3A9B8]" />
                <span>Incidents &amp; Correlation</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("access");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <Key className="w-4 h-4 text-[#A3A9B8]" />
                <span>Access &amp; Key Graph</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("targeting");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <Users className="w-4 h-4 text-[#A3A9B8]" />
                <span>Targeting &amp; Audience</span>
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  onNavigate("lab");
                  onClose();
                }}
                className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
              >
                <FlaskConical className="w-4 h-4 text-[#A3A9B8]" />
                <span>Component Preview &amp; Lab</span>
              </Command.Item>
            </Command.Group>

            {/* Flags in Inventory */}
            {flags.length > 0 && (
              <Command.Group heading="Flags" className="text-xs font-mono text-[#7A8296] px-2 py-1">
                {flags.map((flag) => (
                  <Command.Item
                    key={flag.name}
                    value={flag.name}
                    onSelect={() => {
                      if (onOpenFlag) onOpenFlag(flag.name);
                      else onNavigate("inventory");
                      onClose();
                    }}
                    className="flex items-center gap-3 px-3 py-2 rounded-lg text-xs hover:bg-[#181C26] cursor-pointer text-[#EEF0F5] transition-colors"
                  >
                    <span className="font-mono text-[#2DD4BF]">{flag.name}</span>
                    {flag.description && (
                      <span className="text-xs text-[#A3A9B8] truncate max-w-xs">
                        {flag.description}
                      </span>
                    )}
                    <span
                      className={`ml-auto px-1.5 py-0.5 rounded text-[11px] font-mono ${
                        flag.enabled
                          ? "bg-[#4CC38A]/10 text-[#4CC38A]"
                          : "bg-white/5 text-[#7A8296]"
                      }`}
                    >
                      {flag.enabled ? "Active" : "Off"}
                    </span>
                  </Command.Item>
                ))}
              </Command.Group>
            )}
          </Command.List>

          <div className="px-4 py-2 bg-[#07080D] border-t border-white/8 flex items-center justify-between text-[11px] text-[#7A8296] font-mono">
            <span>Navigation: up/down, Enter</span>
            <span>FlagAtlas Control Plane</span>
          </div>
        </Command>
      </div>
    </div>
  );
};

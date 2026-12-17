import React, { useState, useEffect, useRef } from 'react';
import {
  Sparkles,
  ShieldCheck,
  ShieldAlert,
  Play,
  Network,
  Wrench,
  Terminal,
  FileCheck2,
  Download,
  Check,
  X,
  Loader2,
  ArrowRight,
  Search,
  KeyRound,
  FileCode,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';
import { askAi } from '@/lib/api';
import { toast } from 'sonner';

interface AICommandPaletteProps {
  open: boolean;
  onClose: () => void;
  selectedText: string;
  selectedRange?: { startLine: number; endLine: number };
  activeFile: string;
  fullCode: string;
  onApplyPatch: (newCode: string) => void;
  onAction?: (actionName: string) => void;
  onOpenCompliance?: () => void;
}

interface AICommandItem {
  id: string;
  title: string;
  description: string;
  category: 'remediation' | 'intel' | 'simulation' | 'detection';
  icon: React.ComponentType<{ size?: number; className?: string }>;
  actionType: 'prompt' | 'workspaceAction';
  prompt?: string;
  workspaceAction?: string;
  shortcut?: string;
}

const AI_COMMANDS: AICommandItem[] = [
  // 1. AI Remediation & Hardening
  {
    id: 'fix',
    title: '1-Click AI Defensive Patch',
    description: 'Synthesize verified unified git diff patch via NVIDIA Nemotron',
    category: 'remediation',
    icon: Sparkles,
    actionType: 'workspaceAction',
    workspaceAction: 'fix',
    shortcut: 'Ctrl+.',
  },
  {
    id: 'harden',
    title: 'Harden Code Against Injection',
    description: 'Enforce parameterized queries, safe execution sinks, and boundary isolation',
    category: 'remediation',
    icon: ShieldCheck,
    actionType: 'prompt',
    prompt: 'Harden this code against injection vulnerabilities and enforce strict parameter isolation.',
  },
  {
    id: 'sanitize',
    title: 'Add Input Validation & Sanitization',
    description: 'Inject strict type boundaries, regex validation, and sanitization wrappers',
    category: 'remediation',
    icon: Wrench,
    actionType: 'prompt',
    prompt: 'Add strict input validation, type bounds, and regex sanitization to untrusted arguments.',
  },
  {
    id: 'secrets',
    title: 'Extract Hardcoded Secrets to Environment',
    description: 'Replace exposed keys, passwords, and tokens with safe os.environ retrieval',
    category: 'remediation',
    icon: KeyRound,
    actionType: 'prompt',
    prompt: 'Extract any hardcoded credentials or API tokens into safe environment variable lookups.',
  },

  // 2. Threat Intelligence & Analysis
  {
    id: 'threat_intel',
    title: 'Query Live CVE Threat Intelligence',
    description: 'Fetch real-time CVSS scores, NVD advisories, and EPSS metrics via Tavily Search',
    category: 'intel',
    icon: Network,
    actionType: 'workspaceAction',
    workspaceAction: 'threat',
  },
  {
    id: 'explain',
    title: 'Explain Exploit Mechanics & Vector',
    description: 'Step-by-step walkthrough of root cause, taint flow, and attack impact',
    category: 'intel',
    icon: ShieldAlert,
    actionType: 'prompt',
    prompt: 'Explain the root cause threat vector and how an adversary could exploit this code.',
  },
  {
    id: 'threat_model',
    title: 'View Interactive Threat Model Canvas',
    description: 'Inspect architectural data flow, sources, sanitizers, and execution sinks',
    category: 'intel',
    icon: Network,
    actionType: 'workspaceAction',
    workspaceAction: 'threat',
  },

  // 3. Attack Simulation & Sandbox
  {
    id: 'sandbox',
    title: 'Simulate Exploit in Docker Sandbox',
    description: 'Dispatch real-world exploit payloads into a quarantined isolated container',
    category: 'simulation',
    icon: Play,
    actionType: 'workspaceAction',
    workspaceAction: 'sandbox',
  },
  {
    id: 'scenarios',
    title: 'Run Penetration Test Scenarios',
    description: 'Execute multi-stage attack simulation benchmarks against active code',
    category: 'simulation',
    icon: ShieldAlert,
    actionType: 'workspaceAction',
    workspaceAction: 'simulator',
  },

  // 4. Detection Engineering & Governance
  {
    id: 'sigma',
    title: 'Generate Sigma SIEM Detection Rule',
    description: 'Produce YAML-formatted Sigma rule to catch exploitation in audit logs',
    category: 'detection',
    icon: Terminal,
    actionType: 'prompt',
    prompt: 'Generate a detection Sigma SIEM rule matching attempts to trigger this flaw.',
  },
  {
    id: 'yara',
    title: 'Generate YARA Malware Signature',
    description: 'Create byte and string patterns matching malicious payloads for this weakness',
    category: 'detection',
    icon: FileCode,
    actionType: 'prompt',
    prompt: 'Generate a YARA pattern with strings and condition to detect exploits targeting this weakness.',
  },
  {
    id: 'compliance',
    title: 'Open Compliance Matrix & Armor Score',
    description: 'Audit codebase against OWASP Top 10, CWE Top 25, SOC 2, and PCI-DSS v4.0',
    category: 'detection',
    icon: FileCheck2,
    actionType: 'workspaceAction',
    workspaceAction: 'compliance',
  },
  {
    id: 'export_sarif',
    title: 'Export OASIS SARIF 2.1.0 Report',
    description: 'Download standard SARIF file for GitHub Code Scanning and CI/CD pipelines',
    category: 'detection',
    icon: Download,
    actionType: 'workspaceAction',
    workspaceAction: 'export',
  },
];

export function AICommandPalette({
  open,
  onClose,
  selectedText,
  selectedRange,
  activeFile,
  fullCode,
  onApplyPatch,
  onAction,
  onOpenCompliance,
}: AICommandPaletteProps) {
  const [search, setSearch] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [loading, setLoading] = useState(false);
  const [resultDiff, setResultDiff] = useState<string | null>(null);
  const [explanation, setExplanation] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open) {
      setSearch('');
      setSelectedIndex(0);
      setResultDiff(null);
      setExplanation(null);
      setTimeout(() => inputRef.current?.focus(), 60);
    }
  }, [open]);

  if (!open) return null;

  // Filter commands by search term
  const filteredCommands = AI_COMMANDS.filter(c =>
    c.title.toLowerCase().includes(search.toLowerCase()) ||
    c.description.toLowerCase().includes(search.toLowerCase())
  );

  const handleSelectCommand = async (cmd: AICommandItem) => {
    if (cmd.actionType === 'workspaceAction') {
      onClose();
      if (cmd.workspaceAction === 'compliance') {
        onOpenCompliance?.();
      } else if (cmd.workspaceAction) {
        onAction?.(cmd.workspaceAction);
      }
      return;
    }

    if (cmd.actionType === 'prompt' && cmd.prompt) {
      await executeAIPrompt(cmd.prompt);
    }
  };

  const executeAIPrompt = async (userPrompt: string) => {
    if (!userPrompt.trim()) return;
    setLoading(true);
    setResultDiff(null);
    setExplanation(null);

    const targetCode = selectedText || fullCode;

    try {
      const resp = await askAi({
        question: userPrompt,
        code: targetCode,
        filename: activeFile || 'sample.py',
        line_number: selectedRange?.startLine || 1,
      });

      if (resp && resp.suggested_fix) {
        setResultDiff(resp.suggested_fix);
        if (resp.answer) setExplanation(resp.answer);
        toast.success('NVIDIA Nemotron synthesized defensive patch');
      } else if (resp && resp.answer) {
        setExplanation(resp.answer);
      } else {
        setExplanation('Analysis complete. No immediate security issues found.');
      }
    } catch (err: any) {
      toast.error('AI Command failed: ' + (err.message || 'Network error'));
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      onClose();
      return;
    }

    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setSelectedIndex(i => Math.min(i + 1, Math.max(0, filteredCommands.length - 1)));
      return;
    }

    if (e.key === 'ArrowUp') {
      e.preventDefault();
      setSelectedIndex(i => Math.max(0, i - 1));
      return;
    }

    if (e.key === 'Enter') {
      e.preventDefault();
      if (filteredCommands.length > 0 && selectedIndex < filteredCommands.length) {
        const selected = filteredCommands[selectedIndex];
        if (selected) handleSelectCommand(selected);
      } else if (search.trim()) {
        executeAIPrompt(search);
      }
    }
  };

  return (
    <div
      className="fixed inset-0 z-[100] flex items-start justify-center pt-24 pb-12 px-4 bg-black/75 backdrop-blur-xs select-none animate-in fade-in duration-150 overflow-y-auto"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-2xl bg-[#141514] border border-emerald-500/40 rounded-xl shadow-[0_25px_60px_rgba(0,0,0,0.95)] overflow-hidden flex flex-col my-auto"
        onClick={e => e.stopPropagation()}
      >
        {/* Top Header Bar (100% visible, not hidden under window titlebar) */}
        <div className="flex items-center justify-between px-4 py-3 bg-[#101110] border-b border-border/50">
          <div className="flex items-center gap-2.5">
            <div className="w-6 h-6 rounded-md bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
              <Sparkles size={13} className="animate-pulse" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-mono font-bold tracking-wider text-foreground">
                  KESTREL AI COMMAND ASSISTANT
                </span>
                <Badge variant="outline" className="text-[10px] font-mono text-emerald-400 border-emerald-500/30 px-1.5 py-0">
                  NVIDIA NEMOTRON
                </Badge>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs font-mono text-muted-foreground">
            <span className="hidden sm:inline text-[11px] bg-muted/40 px-2 py-0.5 rounded border border-border/40">
              {activeFile ? activeFile.split('/').pop() : 'Active Workspace'}
            </span>
            <button
              onClick={onClose}
              className="p-1.5 hover:bg-muted/40 rounded-md text-muted-foreground hover:text-foreground transition-colors"
              title="Close (Esc)"
            >
              <X size={15} />
            </button>
          </div>
        </div>

        {/* Search & Prompt Input */}
        <div className="p-3 bg-[#0d0e0d] border-b border-border/40">
          <div className="flex items-center gap-2.5 px-3 py-2 bg-[#121312] border border-border/60 rounded-lg focus-within:border-emerald-500/60 focus-within:ring-1 focus-within:ring-emerald-500/30 transition-all">
            <Search size={15} className="text-muted-foreground shrink-0" />
            <input
              ref={inputRef}
              type="text"
              value={search}
              onChange={e => {
                setSearch(e.target.value);
                setSelectedIndex(0);
              }}
              onKeyDown={handleKeyDown}
              placeholder="Type an AI command (e.g. 'harden', 'sigma', 'cve') or custom security prompt..."
              className="w-full bg-transparent text-xs sm:text-sm text-foreground placeholder:text-muted-foreground/60 outline-hidden font-sans"
              disabled={loading}
            />
            {loading ? (
              <Loader2 size={16} className="animate-spin text-emerald-400 shrink-0" />
            ) : search.trim() ? (
              <Button
                size="sm"
                onClick={() => executeAIPrompt(search)}
                className="h-7 px-2.5 text-xs bg-emerald-600 hover:bg-emerald-500 text-white gap-1 rounded-md shrink-0"
              >
                <span>Ask AI</span>
                <ArrowRight size={11} />
              </Button>
            ) : (
              <kbd className="hidden sm:inline-block text-[10px] font-mono text-muted-foreground/70 bg-muted/30 px-1.5 py-0.5 rounded border border-border/40">
                ↵ Execute
              </kbd>
            )}
          </div>
        </div>

        {/* AI Action Results / Output (If executed) */}
        {resultDiff && (
          <div className="p-4 border-b border-border/40 bg-[#0e100e]">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-mono text-emerald-400 flex items-center gap-1.5">
                <Check size={13} />
                Synthesized Defensive Patch Ready
              </span>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  onClick={() => {
                    onApplyPatch(resultDiff);
                    toast.success('Patched code applied to workspace');
                    onClose();
                  }}
                  className="h-7 px-3 text-xs bg-emerald-600 hover:bg-emerald-500 text-white gap-1.5"
                >
                  <Check size={12} strokeWidth={2.5} />
                  <span>Apply Patch to Disk</span>
                </Button>
              </div>
            </div>
            <pre className="max-h-52 overflow-auto text-[11px] font-mono bg-black/60 p-3 rounded-lg border border-emerald-500/20 text-emerald-300 whitespace-pre-wrap leading-relaxed">
              {resultDiff.slice(0, 1500)}
              {resultDiff.length > 1500 && '\n... [truncated preview]'}
            </pre>
          </div>
        )}

        {explanation && (
          <div className="p-4 border-b border-border/40 bg-[#0e100e]">
            <div className="text-xs font-mono text-cyan-400 mb-1.5 flex items-center gap-1.5">
              <Sparkles size={13} />
              Security Intelligence Walkthrough:
            </div>
            <div className="max-h-52 overflow-auto text-xs font-sans text-muted-foreground bg-black/60 p-3 rounded-lg border border-border/30 leading-relaxed whitespace-pre-wrap">
              {explanation}
            </div>
          </div>
        )}

        {/* Structured Command List (NO FILES! Only useful AI actions) */}
        {!resultDiff && !explanation && (
          <div ref={listRef} className="max-h-80 overflow-y-auto p-2 space-y-1">
            <div className="px-2 pt-1 pb-1.5 text-[10px] font-mono uppercase tracking-wider text-muted-foreground/60">
              Cybersecurity AI Capabilities ({filteredCommands.length})
            </div>

            {filteredCommands.map((cmd, index) => {
              const Icon = cmd.icon;
              const isSelected = index === selectedIndex;
              return (
                <div
                  key={cmd.id}
                  onClick={() => handleSelectCommand(cmd)}
                  className={cn(
                    'flex items-center justify-between px-3 py-2 rounded-lg cursor-pointer transition-colors text-xs font-mono',
                    isSelected
                      ? 'bg-emerald-500/15 border border-emerald-500/40 text-foreground'
                      : 'hover:bg-muted/40 border border-transparent text-muted-foreground hover:text-foreground'
                  )}
                >
                  <div className="flex items-center gap-3 truncate">
                    <div
                      className={cn(
                        'w-7 h-7 rounded-md flex items-center justify-center shrink-0',
                        cmd.category === 'remediation' && 'bg-emerald-500/10 text-emerald-400',
                        cmd.category === 'intel' && 'bg-cyan-500/10 text-cyan-400',
                        cmd.category === 'simulation' && 'bg-red-500/10 text-red-400',
                        cmd.category === 'detection' && 'bg-purple-500/10 text-purple-400'
                      )}
                    >
                      <Icon size={14} />
                    </div>
                    <div className="truncate">
                      <div className="font-semibold text-foreground text-xs flex items-center gap-2">
                        <span>{cmd.title}</span>
                        {cmd.actionType === 'workspaceAction' && (
                          <span className="text-[9px] bg-muted/60 text-muted-foreground px-1 rounded uppercase">
                            Workspace
                          </span>
                        )}
                      </div>
                      <div className="text-[11px] text-muted-foreground truncate">{cmd.description}</div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {cmd.shortcut && (
                      <kbd className="text-[10px] text-muted-foreground/70 bg-muted/40 px-1.5 py-0.5 rounded border border-border/40">
                        {cmd.shortcut}
                      </kbd>
                    )}
                    <ArrowRight size={12} className={isSelected ? 'text-emerald-400' : 'text-transparent'} />
                  </div>
                </div>
              );
            })}

            {filteredCommands.length === 0 && (
              <div className="p-6 text-center text-xs font-mono text-muted-foreground">
                <p>No matching preset commands for "{search}".</p>
                <p className="mt-1 text-emerald-400">Press Enter to run this prompt directly against NVIDIA Nemotron.</p>
              </div>
            )}
          </div>
        )}

        {/* Footer Bar */}
        <div className="px-4 py-2 bg-[#101110] border-t border-border/40 flex items-center justify-between text-[11px] font-mono text-muted-foreground/70">
          <div className="flex items-center gap-3">
            <span>↑↓ Navigate</span>
            <span>↵ Select</span>
            <span>Esc Close</span>
          </div>
          <span>Kestrel AI Engine · Port 8000</span>
        </div>
      </div>
    </div>
  );
}

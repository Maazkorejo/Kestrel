import React, { useState, useRef, useEffect } from 'react';
import {
  ZoomIn,
  ZoomOut,
  RotateCcw,
  Maximize2,
  ShieldAlert,
  ArrowRight,
  Database,
  Terminal,
  Globe,
  Lock,
  Layers,
  Sparkles,
  Play,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

export interface ThreatNodeData {
  id: string;
  type: 'source' | 'sanitizer' | 'gap' | 'sink' | 'asset';
  label: string;
  sublabel: string;
  codeSnippet?: string;
  line?: number;
  file?: string;
  x: number;
  y: number;
}

export interface ThreatEdgeData {
  id: string;
  from: string;
  to: string;
  label?: string;
  animated?: boolean;
}

interface ThreatFlowCanvasProps {
  onNavigateToLine?: (line: number, file?: string) => void;
  onSimulate?: () => void;
}

const DEFAULT_NODES: ThreatNodeData[] = [
  {
    id: 'src-1',
    type: 'source',
    label: 'Untrusted Ingress (API)',
    sublabel: 'request.query.get("target")',
    codeSnippet: 'target = request.query_params["target"]',
    line: 29,
    file: 'src/inference.py',
    x: 40,
    y: 140,
  },
  {
    id: 'gap-1',
    type: 'gap',
    label: 'Validation Gap',
    sublabel: 'Missing regex / IP boundary',
    codeSnippet: '# No sanitization performed',
    line: 38,
    file: 'src/inference.py',
    x: 290,
    y: 140,
  },
  {
    id: 'sink-1',
    type: 'sink',
    label: 'Execution Sink (CWE-78)',
    sublabel: 'subprocess.check_output',
    codeSnippet: 'subprocess.check_output(f"ping {target}", shell=True)',
    line: 48,
    file: 'src/inference.py',
    x: 550,
    y: 140,
  },
  {
    id: 'asset-1',
    type: 'asset',
    label: 'Compromised Asset',
    sublabel: 'Root Shell / Host OS Kernel',
    codeSnippet: '/bin/sh -c id',
    line: 48,
    file: 'src/inference.py',
    x: 810,
    y: 140,
  },
];

const DEFAULT_EDGES: ThreatEdgeData[] = [
  { id: 'e1', from: 'src-1', to: 'gap-1', label: 'Taint Ingress', animated: true },
  { id: 'e2', from: 'gap-1', to: 'sink-1', label: 'Unsanitized Concatenation', animated: true },
  { id: 'e3', from: 'sink-1', to: 'asset-1', label: 'RCE Shell Spawn', animated: true },
];

export function ThreatFlowCanvas({ onNavigateToLine, onSimulate }: ThreatFlowCanvasProps) {
  const [nodes, setNodes] = useState<ThreatNodeData[]>(DEFAULT_NODES);
  const [selectedNode, setSelectedNode] = useState<string>('sink-1');
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState(false);
  const [dragNodeId, setDragNodeId] = useState<string | null>(null);
  const [animatingAttack, setAnimatingAttack] = useState(false);
  const startPanRef = useRef({ x: 0, y: 0 });
  const containerRef = useRef<HTMLDivElement>(null);

  // Handle Dragging Nodes
  const handleNodeMouseDown = (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    setDragNodeId(id);
    setSelectedNode(id);
  };

  // Handle Canvas Panning
  const handleCanvasMouseDown = (e: React.MouseEvent) => {
    if (e.button === 0) {
      setIsPanning(true);
      startPanRef.current = { x: e.clientX - pan.x, y: e.clientY - pan.y };
    }
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (isPanning) {
      setPan({
        x: e.clientX - startPanRef.current.x,
        y: e.clientY - startPanRef.current.y,
      });
    } else if (dragNodeId) {
      const rect = containerRef.current?.getBoundingClientRect();
      if (!rect) return;
      const x = (e.clientX - rect.left - pan.x) / zoom;
      const y = (e.clientY - rect.top - pan.y) / zoom;
      setNodes(prev =>
        prev.map(n => (n.id === dragNodeId ? { ...n, x: Math.max(10, x - 80), y: Math.max(10, y - 40) } : n))
      );
    }
  };

  const handleMouseUp = () => {
    setIsPanning(false);
    setDragNodeId(null);
  };

  const activeNodeData = nodes.find(n => n.id === selectedNode);

  const triggerAttackAnimation = () => {
    setAnimatingAttack(true);
    setTimeout(() => setAnimatingAttack(false), 2400);
    onSimulate?.();
  };

  return (
    <div className="flex flex-col h-[520px] bg-[#0d0e0d] border border-border/50 rounded-xl overflow-hidden select-none">
      {/* Control Toolbar */}
      <div className="flex items-center justify-between px-4 py-2 bg-[#121312] border-b border-border/40 text-xs font-mono">
        <div className="flex items-center gap-2 text-muted-foreground">
          <span className="flex items-center gap-1.5 text-foreground font-semibold">
            <span className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse" />
            Interactive Taint & Threat Canvas
          </span>
          <span className="text-[11px] text-muted-foreground/60 hidden sm:inline">
            Drag nodes to explore data paths
          </span>
        </div>

        <div className="flex items-center gap-2">
          <Button
            size="sm"
            onClick={triggerAttackAnimation}
            className={`h-7 px-2.5 text-xs font-mono gap-1.5 transition-all ${
              animatingAttack
                ? 'bg-red-600 text-white animate-pulse'
                : 'bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/30'
            }`}
          >
            <Play size={11} className={animatingAttack ? 'animate-spin' : ''} />
            <span>{animatingAttack ? 'Simulating Attack Trajectory...' : 'Trace Attack Vector'}</span>
          </Button>

          <div className="h-4 w-px bg-border/60 mx-1" />

          <button
            onClick={() => setZoom(z => Math.min(1.6, z + 0.15))}
            className="p-1.5 hover:bg-muted/40 rounded text-muted-foreground hover:text-foreground"
            title="Zoom In"
          >
            <ZoomIn size={14} />
          </button>
          <button
            onClick={() => setZoom(z => Math.max(0.6, z - 0.15))}
            className="p-1.5 hover:bg-muted/40 rounded text-muted-foreground hover:text-foreground"
            title="Zoom Out"
          >
            <ZoomOut size={14} />
          </button>
          <button
            onClick={() => {
              setZoom(1);
              setPan({ x: 0, y: 0 });
            }}
            className="p-1.5 hover:bg-muted/40 rounded text-muted-foreground hover:text-foreground"
            title="Reset Canvas"
          >
            <RotateCcw size={14} />
          </button>
        </div>
      </div>

      {/* Main Canvas Area */}
      <div
        ref={containerRef}
        onMouseDown={handleCanvasMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        className="relative flex-1 bg-[radial-gradient(#1f221f_1px,transparent_1px)] [background-size:16px_16px] cursor-grab active:cursor-grabbing overflow-hidden"
      >
        {/* Transform Layer for Pan & Zoom */}
        <div
          className="absolute inset-0 origin-top-left transition-transform duration-75"
          style={{
            transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
          }}
        >
          {/* SVG Connection Lines */}
          <svg className="absolute inset-0 w-[2000px] h-[2000px] pointer-events-none">
            <defs>
              <linearGradient id="edgeGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stopColor="#06b6d4" stopOpacity="0.8" />
                <stop offset="50%" stopColor="#f59e0b" stopOpacity="0.8" />
                <stop offset="100%" stopColor="#ef4444" stopOpacity="0.9" />
              </linearGradient>
            </defs>

            {DEFAULT_EDGES.map(edge => {
              const fromNode = nodes.find(n => n.id === edge.from);
              const toNode = nodes.find(n => n.id === edge.to);
              if (!fromNode || !toNode) return null;

              const x1 = fromNode.x + 160;
              const y1 = fromNode.y + 40;
              const x2 = toNode.x;
              const y2 = toNode.y + 40;
              const cx1 = x1 + (x2 - x1) / 2;
              const cy1 = y1;
              const cx2 = x1 + (x2 - x1) / 2;
              const cy2 = y2;
              const pathD = `M ${x1} ${y1} C ${cx1} ${cy1}, ${cx2} ${cy2}, ${x2} ${y2}`;

              return (
                <g key={edge.id}>
                  {/* Outer line glow */}
                  <path
                    d={pathD}
                    fill="none"
                    stroke={animatingAttack ? '#ef4444' : 'url(#edgeGrad)'}
                    strokeWidth={animatingAttack ? '3' : '2'}
                    strokeDasharray={animatingAttack ? '4 4' : 'none'}
                    className={animatingAttack ? 'animate-pulse' : ''}
                    opacity="0.8"
                  />
                  {/* Animated flow particle */}
                  {edge.animated && (
                    <circle r="4" fill={animatingAttack ? '#ff4d4d' : '#00f2fe'}>
                      <animateMotion path={pathD} dur="2s" repeatCount="indefinite" />
                    </circle>
                  )}
                </g>
              );
            })}
          </svg>

          {/* Render Nodes */}
          {nodes.map(node => {
            const isSelected = selectedNode === node.id;
            return (
              <div
                key={node.id}
                onMouseDown={e => handleNodeMouseDown(e, node.id)}
                style={{
                  left: `${node.x}px`,
                  top: `${node.y}px`,
                  width: '180px',
                }}
                className={cn(
                  'absolute p-3 rounded-xl border backdrop-blur-md cursor-pointer transition-shadow shadow-lg select-none',
                  node.type === 'source' && 'bg-cyan-950/40 border-cyan-500/40 hover:border-cyan-400',
                  node.type === 'gap' && 'bg-amber-950/40 border-amber-500/40 hover:border-amber-400',
                  node.type === 'sink' && 'bg-red-950/50 border-red-500/50 hover:border-red-400',
                  node.type === 'asset' && 'bg-purple-950/40 border-purple-500/40 hover:border-purple-400',
                  isSelected && 'ring-2 ring-emerald-400 shadow-emerald-500/20 shadow-xl'
                )}
              >
                <div className="flex items-center justify-between mb-1.5">
                  <span
                    className={cn(
                      'text-[9px] font-mono font-bold px-1.5 py-0.5 rounded tracking-wider uppercase',
                      node.type === 'source' && 'bg-cyan-500/20 text-cyan-300',
                      node.type === 'gap' && 'bg-amber-500/20 text-amber-300',
                      node.type === 'sink' && 'bg-red-500/20 text-red-300',
                      node.type === 'asset' && 'bg-purple-500/20 text-purple-300'
                    )}
                  >
                    {node.type}
                  </span>
                  {node.line && (
                    <span className="text-[10px] font-mono text-muted-foreground">Line {node.line}</span>
                  )}
                </div>

                <div className="text-xs font-semibold text-foreground truncate">{node.label}</div>
                <div className="text-[11px] font-mono text-muted-foreground truncate">{node.sublabel}</div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Selected Node Details Bar */}
      {activeNodeData && (
        <div className="px-4 py-2.5 bg-[#101110] border-t border-border/40 flex items-center justify-between text-xs font-mono">
          <div className="flex items-center gap-3 truncate">
            <span className="text-muted-foreground uppercase text-[10px]">Selected Target:</span>
            <span className="font-semibold text-foreground">{activeNodeData.label}</span>
            <span className="text-muted-foreground hidden sm:inline">
              ({activeNodeData.file || 'source'}:{activeNodeData.line})
            </span>
            {activeNodeData.codeSnippet && (
              <code className="text-emerald-400 text-[11px] bg-black/40 px-2 py-0.5 rounded border border-border/40 truncate max-w-sm">
                {activeNodeData.codeSnippet}
              </code>
            )}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {activeNodeData.line && (
              <Button
                size="sm"
                variant="outline"
                onClick={() => onNavigateToLine?.(activeNodeData.line!, activeNodeData.file)}
                className="h-6 px-2.5 text-[11px] border-emerald-500/40 text-emerald-400 hover:bg-emerald-500/10 gap-1"
              >
                <span>Jump to Line {activeNodeData.line}</span>
                <ArrowRight size={11} />
              </Button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

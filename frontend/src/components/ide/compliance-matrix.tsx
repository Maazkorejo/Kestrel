import React, { useState } from 'react';
import {
  ShieldCheck,
  ShieldAlert,
  ShieldX,
  FileCheck2,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Download,
  ExternalLink,
  ChevronRight,
  Layers,
  Sparkles,
  X,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { type Finding } from './data';
import { exportSarifReport } from '@/lib/api';
import { toast } from 'sonner';

interface ComplianceMatrixProps {
  open: boolean;
  onClose: () => void;
  findings: Finding[];
  onSelectFinding: (finding: Finding) => void;
  onOpenDiff: () => void;
}

type FrameworkTab = 'owasp' | 'cwe' | 'soc2' | 'pci';

const OWASP_CATEGORIES = [
  { id: 'A01', name: 'A01:2021 - Broken Access Control', cwes: ['CWE-22', 'CWE-285', 'CWE-639'] },
  { id: 'A02', name: 'A02:2021 - Cryptographic Failures', cwes: ['CWE-327', 'CWE-328', 'CWE-798'] },
  { id: 'A03', name: 'A03:2021 - Injection (SQLi, Command Injection)', cwes: ['CWE-89', 'CWE-78', 'CWE-77'] },
  { id: 'A04', name: 'A04:2021 - Insecure Design', cwes: ['CWE-209', 'CWE-502'] },
  { id: 'A05', name: 'A05:2021 - Security Misconfiguration', cwes: ['CWE-489', 'CWE-1104', 'CWE-16'] },
  { id: 'A06', name: 'A06:2021 - Vulnerable & Outdated Components', cwes: ['CWE-1104', 'CWE-1395'] },
  { id: 'A07', name: 'A07:2021 - Identification & Auth Failures', cwes: ['CWE-287', 'CWE-384'] },
  { id: 'A08', name: 'A08:2021 - Software & Data Integrity Failures', cwes: ['CWE-502', 'CWE-829'] },
  { id: 'A09', name: 'A09:2021 - Security Logging & Monitoring Failures', cwes: ['CWE-778', 'CWE-117'] },
  { id: 'A10', name: 'A10:2021 - Server-Side Request Forgery (SSRF)', cwes: ['CWE-918'] },
];

const SOC2_CONTROLS = [
  { id: 'CC6.1', name: 'Logical Access Controls', desc: 'Prevent unauthorized credential exposure and access', cwes: ['CWE-798', 'CWE-287'] },
  { id: 'CC6.6', name: 'Boundary Protection', desc: 'Defend execution boundaries and validate untrusted input', cwes: ['CWE-78', 'CWE-89', 'CWE-22'] },
  { id: 'CC7.1', name: 'Vulnerability Management', desc: 'Identify, track, and remediate known vulnerabilities', cwes: ['ALL'] },
  { id: 'CC8.1', name: 'Change Management & Integrity', desc: 'Prevent deserialization tampering and unpinned dependencies', cwes: ['CWE-502', 'CWE-1104'] },
];

const PCI_DSS_REQS = [
  { id: 'Req 6.2', name: 'Custom Software Security', desc: 'Protect code from injection and memory vulnerabilities', cwes: ['CWE-78', 'CWE-89'] },
  { id: 'Req 6.4', name: 'Public-Facing Web Defenses', desc: 'Defend against OWASP Top 10 web attack surfaces', cwes: ['CWE-89', 'CWE-22', 'CWE-489'] },
  { id: 'Req 8.2', name: 'User Authentication & Secrets', desc: 'Enforce strong cryptographic storage and no hardcoded keys', cwes: ['CWE-798', 'CWE-327'] },
];

export function ComplianceMatrix({
  open,
  onClose,
  findings,
  onSelectFinding,
  onOpenDiff,
}: ComplianceMatrixProps) {
  const [activeTab, setActiveTab] = useState<FrameworkTab>('owasp');

  if (!open) return null;

  const highCount = findings.filter(f => f.severity === 'HIGH').length;
  const mediumCount = findings.filter(f => f.severity === 'MEDIUM').length;
  const lowCount = findings.filter(f => f.severity === 'LOW').length;

  const armorScore = Math.max(10, Math.min(100, 100 - (highCount * 20 + mediumCount * 8 + lowCount * 3)));

  const handleExportSarif = async () => {
    try {
      const resp = await exportSarifReport();
      const blob = new Blob([JSON.stringify(resp, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'kestrel-compliance-sarif.json';
      a.click();
      URL.revokeObjectURL(url);
      toast.success('OASIS SARIF 2.1.0 report exported');
    } catch {
      toast.error('Failed to export SARIF report');
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-xs select-none animate-in fade-in duration-150">
      <div
        className="w-full max-w-4xl max-h-[85vh] bg-[#141514] border border-border/70 rounded-xl shadow-2xl flex flex-col overflow-hidden"
        onClick={e => e.stopPropagation()}
      >
        {/* Modal Header */}
        <div className="flex items-center justify-between px-6 py-4 bg-[#101110] border-b border-border/50">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
              <ShieldCheck size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold text-foreground">Security Posture & Compliance Matrix</h2>
                <Badge variant="outline" className="text-emerald-400 border-emerald-500/30 text-[10px] font-mono">
                  Continuous Audit
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                Automated mapping of volatile AST findings to global cybersecurity frameworks.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="outline"
              onClick={handleExportSarif}
              className="h-8 gap-1.5 text-xs border-border/60 text-muted-foreground hover:text-foreground"
            >
              <Download size={13} />
              <span>Export SARIF</span>
            </Button>
            <button
              onClick={onClose}
              className="p-1.5 hover:bg-muted/40 rounded-md text-muted-foreground hover:text-foreground transition-colors"
            >
              <X size={16} />
            </button>
          </div>
        </div>

        {/* Armor Score Banner */}
        <div className="px-6 py-3.5 bg-gradient-to-r from-emerald-950/20 via-black/40 to-cyan-950/20 border-b border-border/40 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <div
                className={`text-2xl font-bold font-mono ${
                  armorScore >= 90
                    ? 'text-emerald-400'
                    : armorScore >= 70
                    ? 'text-yellow-400'
                    : 'text-red-400'
                }`}
              >
                {armorScore}/100
              </div>
              <div className="text-xs font-mono">
                <div className="font-semibold text-foreground">
                  {armorScore >= 90 ? 'Defended' : armorScore >= 70 ? 'Moderate Risk' : 'Critical Exposure'}
                </div>
                <div className="text-[10px] text-muted-foreground">Calculated Repository Armor</div>
              </div>
            </div>

            <div className="h-6 w-px bg-border/60 mx-1" />

            <div className="flex items-center gap-3 text-xs font-mono">
              <span className="flex items-center gap-1.5 text-red-400">
                <XCircle size={14} />
                <span>{highCount} High/Critical</span>
              </span>
              <span className="flex items-center gap-1.5 text-yellow-400">
                <AlertTriangle size={14} />
                <span>{mediumCount} Medium</span>
              </span>
              <span className="flex items-center gap-1.5 text-blue-400">
                <ShieldCheck size={14} />
                <span>{lowCount} Low</span>
              </span>
            </div>
          </div>

          <div className="text-[11px] font-mono text-muted-foreground flex items-center gap-1">
            <span>Audit Standard:</span>
            <span className="text-foreground font-semibold">NIST / OWASP 2024</span>
          </div>
        </div>

        {/* Framework Tabs Navigation */}
        <div className="flex border-b border-border/40 px-6 bg-[#0f100f] gap-1">
          {[
            { id: 'owasp', label: 'OWASP Top 10 (2021)' },
            { id: 'cwe', label: 'CWE Top 25 Most Dangerous' },
            { id: 'soc2', label: 'SOC 2 Type II Controls' },
            { id: 'pci', label: 'PCI-DSS v4.0 Standard' },
          ].map(tab => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as FrameworkTab)}
              className={`px-4 py-2.5 text-xs font-mono border-b-2 transition-colors ${
                activeTab === tab.id
                  ? 'border-emerald-400 text-emerald-400 font-semibold'
                  : 'border-transparent text-muted-foreground hover:text-foreground'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Tab Content Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-3">
          {activeTab === 'owasp' && (
            <div className="space-y-2.5">
              {OWASP_CATEGORIES.map(cat => {
                const matched = findings.filter(f => cat.cwes.includes(f.cwe));
                const isFailing = matched.length > 0;
                return (
                  <div
                    key={cat.id}
                    className={`p-3.5 rounded-lg border transition-all ${
                      isFailing
                        ? 'bg-red-950/10 border-red-500/30'
                        : 'bg-[#121312] border-border/30 opacity-80'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2.5">
                        {isFailing ? (
                          <XCircle size={16} className="text-red-400 shrink-0" />
                        ) : (
                          <CheckCircle2 size={16} className="text-emerald-400 shrink-0" />
                        )}
                        <span className="text-xs font-medium text-foreground">{cat.name}</span>
                      </div>
                      <Badge
                        variant="outline"
                        className={`text-[10px] font-mono ${
                          isFailing
                            ? 'border-red-500/40 text-red-400 bg-red-500/10'
                            : 'border-emerald-500/40 text-emerald-400 bg-emerald-500/10'
                        }`}
                      >
                        {isFailing ? `${matched.length} Violation(s)` : 'Compliant'}
                      </Badge>
                    </div>

                    {isFailing && (
                      <div className="mt-2.5 pl-6 space-y-1.5 border-t border-red-500/10 pt-2">
                        {matched.map(f => (
                          <div
                            key={f.id}
                            className="flex items-center justify-between text-[11px] font-mono text-muted-foreground hover:text-foreground cursor-pointer group"
                            onClick={() => {
                              onSelectFinding(f);
                              onClose();
                            }}
                          >
                            <span>
                              • {f.title} <span className="text-red-400">({f.cwe})</span> in {f.file}:{f.line}
                            </span>
                            <span className="text-emerald-400 opacity-0 group-hover:opacity-100 flex items-center gap-1 transition-opacity">
                              Inspect <ChevronRight size={11} />
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {activeTab === 'cwe' && (
            <div className="space-y-2.5">
              {['CWE-78', 'CWE-89', 'CWE-798', 'CWE-22', 'CWE-502', 'CWE-489'].map(cwe => {
                const matched = findings.filter(f => f.cwe === cwe);
                const isFailing = matched.length > 0;
                return (
                  <div
                    key={cwe}
                    className={`p-3.5 rounded-lg border ${
                      isFailing ? 'bg-red-950/15 border-red-500/40' : 'bg-[#121312] border-border/30'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-mono font-bold text-foreground">{cwe}</span>
                        <span className="text-xs text-muted-foreground">
                          {cwe === 'CWE-78' && 'OS Command Injection'}
                          {cwe === 'CWE-89' && 'Improper Neutralization of Special Elements used in an SQL Command'}
                          {cwe === 'CWE-798' && 'Use of Hard-coded Credentials'}
                          {cwe === 'CWE-22' && 'Improper Limitation of a Pathname to a Restricted Directory'}
                          {cwe === 'CWE-502' && 'Deserialization of Untrusted Data'}
                          {cwe === 'CWE-489' && 'Active Debug Code in Production Environment'}
                        </span>
                      </div>
                      <Badge
                        variant="outline"
                        className={`text-[10px] font-mono ${
                          isFailing ? 'border-red-500 text-red-400 bg-red-500/10' : 'border-border text-muted-foreground'
                        }`}
                      >
                        {isFailing ? `${matched.length} Detected` : 'Zero Findings'}
                      </Badge>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {activeTab === 'soc2' && (
            <div className="space-y-2.5">
              {SOC2_CONTROLS.map(ctrl => {
                const matched = findings.filter(f => ctrl.cwes.includes('ALL') || ctrl.cwes.includes(f.cwe));
                const isFailing = matched.length > 0;
                return (
                  <div
                    key={ctrl.id}
                    className={`p-3.5 rounded-lg border ${
                      isFailing ? 'bg-amber-950/10 border-amber-500/30' : 'bg-[#121312] border-border/30'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="text-xs font-mono font-semibold text-foreground">
                          {ctrl.id}: {ctrl.name}
                        </div>
                        <div className="text-[11px] text-muted-foreground">{ctrl.desc}</div>
                      </div>
                      <Badge
                        variant="outline"
                        className={`text-[10px] font-mono ${
                          isFailing ? 'border-amber-500/40 text-amber-400 bg-amber-500/10' : 'border-emerald-500/40 text-emerald-400'
                        }`}
                      >
                        {isFailing ? 'Audit Flagged' : 'Pass'}
                      </Badge>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {activeTab === 'pci' && (
            <div className="space-y-2.5">
              {PCI_DSS_REQS.map(req => {
                const matched = findings.filter(f => req.cwes.includes(f.cwe));
                const isFailing = matched.length > 0;
                return (
                  <div
                    key={req.id}
                    className={`p-3.5 rounded-lg border ${
                      isFailing ? 'bg-red-950/10 border-red-500/30' : 'bg-[#121312] border-border/30'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="text-xs font-mono font-semibold text-foreground">
                          PCI-DSS {req.id}: {req.name}
                        </div>
                        <div className="text-[11px] text-muted-foreground">{req.desc}</div>
                      </div>
                      <Badge
                        variant="outline"
                        className={`text-[10px] font-mono ${
                          isFailing ? 'border-red-500/40 text-red-400 bg-red-500/10' : 'border-emerald-500/40 text-emerald-400'
                        }`}
                      >
                        {isFailing ? 'Non-Compliant' : 'Compliant'}
                      </Badge>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Modal Footer */}
        <div className="px-6 py-3 bg-[#101110] border-t border-border/40 flex items-center justify-between text-xs">
          <div className="text-muted-foreground text-[11px] font-mono">
            {highCount > 0 ? (
              <span className="text-red-400">
                Remediate {highCount} High/Critical issue(s) to achieve SOC 2 / OWASP compliance.
              </span>
            ) : (
              <span className="text-emerald-400">All primary regulatory controls passing.</span>
            )}
          </div>
          <Button
            size="sm"
            onClick={() => {
              onClose();
              onOpenDiff();
            }}
            disabled={findings.length === 0}
            className="h-7 text-xs bg-emerald-600 hover:bg-emerald-500 text-white gap-1.5"
          >
            <Sparkles size={12} />
            <span>Launch AI Remediation</span>
          </Button>
        </div>
      </div>
    </div>
  );
}

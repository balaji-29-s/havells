"use client";

import useSWR from "swr";
import {
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Activity,
  Zap,
  Database,
  Brain,
  ShieldCheck,
} from "lucide-react";
import { fetchHealth, fetchAgentMetrics } from "@/lib/api";
import { cn } from "@/lib/utils";

export function SystemHealthPage() {
  const { data: health, isLoading: healthLoading } = useSWR(
    "system-health",
    fetchHealth,
    { refreshInterval: 15000 }
  );

  const { data: metrics, isLoading: metricsLoading } = useSWR(
    "agent-metrics",
    () => fetchAgentMetrics(24)
  );

  const StatusIcon = ({ status }: { status: string }) => {
    if (status === "healthy") return <CheckCircle2 size={16} className="text-emerald-500" aria-label="Healthy" />;
    if (status === "degraded") return <AlertTriangle size={16} className="text-yellow-500" aria-label="Degraded" />;
    return <XCircle size={16} className="text-red-500" aria-label="Unhealthy" />;
  };

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">System Health</h1>
        <p className="text-muted-foreground text-sm mt-1">
          Real-time monitoring of all system components and agent performance
        </p>
      </div>

      {/* Overall status banner */}
      <div
        className={cn(
          "rounded-xl border p-4 flex items-center gap-3",
          health?.status === "healthy"
            ? "bg-emerald-50 border-emerald-200"
            : health?.status === "degraded"
            ? "bg-yellow-50 border-yellow-200"
            : "bg-red-50 border-red-200"
        )}
        role="status"
        aria-live="polite"
      >
        <Activity
          size={20}
          className={
            health?.status === "healthy" ? "text-emerald-600" :
            health?.status === "degraded" ? "text-yellow-600" : "text-red-600"
          }
          aria-hidden="true"
        />
        <div>
          <p className="font-semibold text-sm">
            System Status:{" "}
            <span className="capitalize">
              {healthLoading ? "Checking…" : health?.status ?? "Unknown"}
            </span>
          </p>
          <p className="text-xs text-muted-foreground">
            {health?.service} v{health?.version}
          </p>
        </div>
      </div>

      {/* Dependency checks */}
      <div>
        <h2 className="font-semibold mb-3 flex items-center gap-2">
          <Database size={15} aria-hidden="true" />
          Infrastructure
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {Object.entries(health?.checks ?? {}).map(([service, check]) => (
            <div
              key={service}
              className="rounded-xl border bg-card p-4 flex items-start gap-3"
              role="article"
              aria-label={`${service} status`}
            >
              <StatusIcon status={check.status} />
              <div>
                <p className="font-medium text-sm capitalize">{service}</p>
                <p className={cn(
                  "text-xs mt-0.5",
                  check.status === "healthy" ? "text-emerald-600" : "text-red-500"
                )}>
                  {check.status}
                  {check.latency_ms !== undefined && ` · ${check.latency_ms}ms`}
                </p>
                {check.error && (
                  <p className="text-xs text-red-500 mt-0.5 font-mono">{check.error}</p>
                )}
                {(check as any).review_embeddings !== undefined && (
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {(check as any).review_embeddings.toLocaleString()} embeddings
                  </p>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Agent performance metrics */}
      <div>
        <h2 className="font-semibold mb-3 flex items-center gap-2">
          <Brain size={15} aria-hidden="true" />
          Agent Performance (Last 24h)
        </h2>
        {metricsLoading ? (
          <div className="text-muted-foreground text-sm py-4">Loading agent metrics…</div>
        ) : (
          <div className="rounded-xl border bg-card overflow-hidden">
            <table className="w-full text-sm" role="grid" aria-label="Agent performance metrics">
              <thead>
                <tr className="border-b bg-muted/30">
                  <th className="text-left px-4 py-3 text-xs font-semibold text-muted-foreground">Agent</th>
                  <th className="text-right px-4 py-3 text-xs font-semibold text-muted-foreground">Runs</th>
                  <th className="text-right px-4 py-3 text-xs font-semibold text-muted-foreground">Success %</th>
                  <th className="text-right px-4 py-3 text-xs font-semibold text-muted-foreground">Refusal %</th>
                  <th className="text-right px-4 py-3 text-xs font-semibold text-muted-foreground">Avg Latency</th>
                  <th className="text-right px-4 py-3 text-xs font-semibold text-muted-foreground">Grounding %</th>
                  <th className="text-right px-4 py-3 text-xs font-semibold text-muted-foreground">Tokens</th>
                </tr>
              </thead>
              <tbody>
                {((metrics as any)?.agents ?? []).map((agent: any) => (
                  <tr key={agent.agent} className="border-b last:border-0 hover:bg-muted/20">
                    <td className="px-4 py-3 font-mono text-xs">{agent.agent}</td>
                    <td className="px-4 py-3 text-right">{agent.total_runs}</td>
                    <td className="px-4 py-3 text-right">
                      <span className={cn(
                        "font-medium",
                        agent.success_rate >= 95 ? "text-emerald-600" :
                        agent.success_rate >= 80 ? "text-yellow-600" : "text-red-500"
                      )}>
                        {agent.success_rate}%
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right text-muted-foreground">
                      {agent.refusal_rate}%
                    </td>
                    <td className="px-4 py-3 text-right">{agent.avg_latency_ms}ms</td>
                    <td className="px-4 py-3 text-right">
                      <span className={cn(
                        "font-medium",
                        agent.grounding_rate >= 80 ? "text-emerald-600" :
                        agent.grounding_rate >= 60 ? "text-yellow-600" : "text-red-500"
                      )}>
                        {agent.grounding_rate}%
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right text-xs font-mono text-muted-foreground">
                      {agent.total_tokens.toLocaleString()}
                    </td>
                  </tr>
                ))}
                {((metrics as any)?.agents ?? []).length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-muted-foreground text-sm">
                      No agent activity in the last 24 hours
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Hallucination safeguards status */}
      <div className="rounded-xl border bg-emerald-50 border-emerald-200 p-4 flex items-start gap-3">
        <ShieldCheck size={20} className="text-emerald-600 shrink-0 mt-0.5" aria-hidden="true" />
        <div className="space-y-1">
          <p className="font-semibold text-sm text-emerald-800">Hallucination Safeguards Active</p>
          <ul className="text-xs text-emerald-700 space-y-0.5 list-disc list-inside">
            <li>Evidence-before-generation enforced on all query responses</li>
            <li>Minimum {3} evidence reviews required before answering</li>
            <li>Grounding agent validates every generated claim</li>
            <li>Statistical hallucination detector active (no invented numbers)</li>
            <li>Automatic refusal when evidence is insufficient</li>
          </ul>
        </div>
      </div>
    </div>
  );
}

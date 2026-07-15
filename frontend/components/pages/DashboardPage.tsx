"use client";

import useSWR from "swr";
import {
  AlertTriangle,
  TrendingUp,
  Star,
  MessageSquare,
  Package,
  ShieldCheck,
  Zap,
} from "lucide-react";
import { fetchDashboardOverview, fetchPriorityIssues } from "@/lib/api";
import { MetricCard } from "@/components/ui/MetricCard";
import { PriorityIssueTable } from "@/components/dashboard/PriorityIssueTable";
import { ProductHealthGrid } from "@/components/dashboard/ProductHealthGrid";
import { cn, priorityColor, trendColor, trendIcon } from "@/lib/utils";

export function DashboardPage() {
  const { data: overview, error: overviewError, isLoading } = useSWR(
    "dashboard-overview",
    fetchDashboardOverview,
    { refreshInterval: 30000 }
  );

  const { data: priorityIssues } = useSWR(
    "priority-issues",
    () => fetchPriorityIssues(10)
  );

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-havells-red" />
      </div>
    );
  }

  if (overviewError) {
    return (
      <div className="flex items-center justify-center h-full text-destructive gap-2">
        <AlertTriangle size={20} />
        <span>Failed to load dashboard. Check system health.</span>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            Customer Intelligence Dashboard
          </h1>
          <p className="text-muted-foreground text-sm mt-1">
            Evidence-grounded insights from{" "}
            <strong>{overview?.total_reviews?.toLocaleString()}</strong> customer reviews
          </p>
        </div>
        <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs font-medium">
          <ShieldCheck size={12} />
          Grounding Active
        </div>
      </div>

      {/* KPI Metrics */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <MetricCard
          title="Total Reviews"
          value={overview?.total_reviews?.toLocaleString() ?? "—"}
          icon={MessageSquare}
          description="Processed & analyzed"
        />
        <MetricCard
          title="Avg Rating"
          value={overview?.avg_rating ? `${overview.avg_rating.toFixed(1)}/5` : "—"}
          icon={Star}
          description="Across all products"
          valueClassName={
            (overview?.avg_rating ?? 0) >= 4
              ? "text-emerald-600"
              : (overview?.avg_rating ?? 0) >= 3
              ? "text-yellow-600"
              : "text-red-600"
          }
        />
        <MetricCard
          title="Critical Issues"
          value={overview?.critical_issues?.toString() ?? "0"}
          icon={AlertTriangle}
          description="Require immediate action"
          valueClassName={
            (overview?.critical_issues ?? 0) > 0 ? "text-red-600 animate-pulse-critical" : ""
          }
        />
        <MetricCard
          title="Emerging Issues"
          value={overview?.emerging_issues?.toString() ?? "0"}
          icon={TrendingUp}
          description="Rising trend detected"
          valueClassName={
            (overview?.emerging_issues ?? 0) > 0 ? "text-orange-500" : ""
          }
        />
      </div>

      {/* Two-column layout */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Priority Issues Table — 2/3 width */}
        <div className="lg:col-span-2 space-y-3">
          <div className="flex items-center gap-2">
            <Zap size={16} className="text-havells-red" />
            <h2 className="font-semibold">Top Priority Issues</h2>
          </div>
          <PriorityIssueTable issues={priorityIssues ?? []} />
        </div>

        {/* Critical Theme Alerts — 1/3 width */}
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <AlertTriangle size={16} className="text-havells-red" />
            <h2 className="font-semibold">Critical Alerts</h2>
          </div>
          <div className="space-y-2">
            {(overview?.recent_critical_themes ?? []).length === 0 ? (
              <div className="text-center py-8 text-muted-foreground text-sm">
                No critical issues detected
              </div>
            ) : (
              overview?.recent_critical_themes.map((theme) => (
                <div
                  key={theme.theme_name}
                  className="p-3 rounded-lg border bg-card space-y-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-medium leading-tight">{theme.theme_name}</p>
                    <span
                      className={cn(
                        "text-xs px-2 py-0.5 rounded-full border font-medium shrink-0",
                        priorityColor(theme.priority)
                      )}
                    >
                      {theme.priority}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 text-xs text-muted-foreground">
                    <span>{theme.review_count} reviews</span>
                    <span
                      className={cn(
                        "font-medium",
                        trendColor(theme.trend_direction)
                      )}
                    >
                      {trendIcon(theme.trend_direction)} {theme.trend_direction}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Product Health Grid */}
      <div>
        <div className="flex items-center gap-2 mb-3">
          <Package size={16} className="text-havells-red" />
          <h2 className="font-semibold">Product Health Overview</h2>
        </div>
        <ProductHealthGrid products={overview?.top_products ?? []} />
      </div>
    </div>
  );
}

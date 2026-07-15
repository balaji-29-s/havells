"use client";

import { cn, priorityColor, trendColor, trendIcon } from "@/lib/utils";
import type { PriorityIssue } from "@/lib/api";

interface PriorityIssueTableProps {
  issues: PriorityIssue[];
}

export function PriorityIssueTable({ issues }: PriorityIssueTableProps) {
  if (issues.length === 0) {
    return (
      <div className="rounded-xl border bg-card p-8 text-center text-muted-foreground text-sm">
        No priority issues found. Upload reviews to get started.
      </div>
    );
  }

  return (
    <div className="rounded-xl border bg-card overflow-hidden">
      <table className="w-full text-sm" role="grid" aria-label="Priority issues ranked by business impact">
        <thead>
          <tr className="border-b bg-muted/30">
            <th className="text-left px-4 py-3 text-xs font-semibold text-muted-foreground w-8">#</th>
            <th className="text-left px-4 py-3 text-xs font-semibold text-muted-foreground">Issue</th>
            <th className="text-left px-4 py-3 text-xs font-semibold text-muted-foreground">Product</th>
            <th className="text-left px-4 py-3 text-xs font-semibold text-muted-foreground">Priority</th>
            <th className="text-right px-4 py-3 text-xs font-semibold text-muted-foreground">Reviews</th>
            <th className="text-left px-4 py-3 text-xs font-semibold text-muted-foreground">Trend</th>
            <th className="text-right px-4 py-3 text-xs font-semibold text-muted-foreground">Score</th>
          </tr>
        </thead>
        <tbody>
          {issues.map((issue) => (
            <tr
              key={issue.theme_id}
              className="border-b last:border-0 hover:bg-muted/20 transition-colors"
            >
              <td className="px-4 py-3 text-muted-foreground font-mono text-xs">
                {issue.rank}
              </td>
              <td className="px-4 py-3">
                <p className="font-medium leading-tight">{issue.theme_name}</p>
              </td>
              <td className="px-4 py-3 text-muted-foreground text-xs">
                {issue.product_name}
              </td>
              <td className="px-4 py-3">
                <span
                  className={cn(
                    "text-xs px-2 py-0.5 rounded-full border font-medium",
                    priorityColor(issue.priority)
                  )}
                >
                  {issue.priority}
                </span>
              </td>
              <td className="px-4 py-3 text-right font-medium">
                {issue.review_count.toLocaleString()}
              </td>
              <td className="px-4 py-3">
                <span
                  className={cn(
                    "text-sm font-medium",
                    trendColor(issue.trend_direction)
                  )}
                  aria-label={`Trend: ${issue.trend_direction}`}
                >
                  {trendIcon(issue.trend_direction)} {issue.trend_direction ?? "—"}
                </span>
              </td>
              <td className="px-4 py-3 text-right">
                <div className="flex items-center justify-end gap-2">
                  <div className="w-16 h-1.5 bg-muted rounded-full overflow-hidden">
                    <div
                      className={cn(
                        "h-full rounded-full",
                        issue.priority_score >= 0.75 ? "bg-red-500" :
                        issue.priority_score >= 0.5  ? "bg-orange-500" :
                        issue.priority_score >= 0.25 ? "bg-yellow-500" :
                        "bg-green-500"
                      )}
                      style={{ width: `${Math.round(issue.priority_score * 100)}%` }}
                      aria-hidden="true"
                    />
                  </div>
                  <span className="text-xs font-mono text-muted-foreground w-8 text-right">
                    {Math.round(issue.priority_score * 100)}
                  </span>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

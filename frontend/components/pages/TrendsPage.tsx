"use client";

import { useState } from "react";
import useSWR from "swr";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
  Legend,
  BarChart,
  Bar,
} from "recharts";
import { TrendingUp, TrendingDown, Minus, Zap } from "lucide-react";
import { fetchTrends, fetchThemeTrends, fetchProducts } from "@/lib/api";
import { cn, trendColor, priorityColor } from "@/lib/utils";

const DAYS_OPTIONS = [7, 14, 30, 60, 90];

export function TrendsPage() {
  const [days, setDays] = useState(30);
  const { data: products } = useSWR("all-products", () => fetchProducts());
  const [productId, setProductId] = useState("");

  const activeId = productId || (products?.[0]?.id ?? "");

  const { data: trends, isLoading } = useSWR(
    activeId ? [`trends`, activeId, days] : null,
    () => fetchTrends(activeId, days),
    { refreshInterval: 60000 }
  );

  const { data: themeTrends } = useSWR(
    activeId ? [`theme-trends`, activeId] : null,
    () => fetchThemeTrends(activeId)
  );

  const spikeDates = trends?.filter((d) => d.is_spike).map((d) => d.date) ?? [];

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Trend Analytics</h1>
          <p className="text-muted-foreground text-sm mt-1">
            Issue velocity, moving averages, and spike detection
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap justify-end">
          {/* Product selector */}
          {(products ?? []).length > 0 && (
            <select
              value={activeId}
              onChange={(e) => setProductId(e.target.value)}
              className="border rounded-lg px-3 py-1.5 text-sm bg-card focus:outline-none focus:ring-2 focus:ring-havells-red/40"
              aria-label="Select product"
            >
              {(products ?? []).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          )}
          {/* Days selector */}
          <div className="flex items-center gap-1 rounded-lg border bg-card p-1" role="group" aria-label="Select time range">
            {DAYS_OPTIONS.map((d) => (
              <button
                key={d}
                onClick={() => setDays(d)}
                className={cn(
                  "px-3 py-1.5 text-sm rounded-md transition-colors",
                  days === d
                    ? "bg-havells-red text-white"
                    : "text-muted-foreground hover:text-foreground hover:bg-muted"
                )}
                aria-pressed={days === d}
              >
                {d}d
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Review volume trend */}
      <div className="rounded-xl border bg-card p-5">
        <div className="flex items-center gap-2 mb-4">
          <TrendingUp size={16} className="text-havells-red" aria-hidden="true" />
          <h2 className="font-semibold">Review Volume &amp; Complaints</h2>
          {spikeDates.length > 0 && (
            <span className="flex items-center gap-1 text-xs text-red-600 bg-red-50 border border-red-100 px-2 py-0.5 rounded-full ml-auto">
              <Zap size={10} aria-hidden="true" />
              {spikeDates.length} spike{spikeDates.length > 1 ? "s" : ""} detected
            </span>
          )}
        </div>

        {isLoading ? (
          <div className="h-64 flex items-center justify-center text-muted-foreground text-sm">
            Loading trend data…
          </div>
        ) : (
          <ResponsiveContainer width="100%" height={280}>
            <AreaChart data={trends ?? []} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
              <defs>
                <linearGradient id="reviewGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#003DA5" stopOpacity={0.15} />
                  <stop offset="95%" stopColor="#003DA5" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="complaintGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#E3001B" stopOpacity={0.15} />
                  <stop offset="95%" stopColor="#E3001B" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
              <XAxis
                dataKey="date"
                tick={{ fontSize: 11 }}
                tickFormatter={(d) => d.slice(5)}
              />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip
                contentStyle={{ fontSize: 12, borderRadius: 8 }}
                formatter={(val: number, name: string) => [val, name === "review_count" ? "Reviews" : name === "complaint_count" ? "Complaints" : "MA 7d"]}
              />
              <Legend wrapperStyle={{ fontSize: 12 }} />

              {/* Spike markers */}
              {spikeDates.map((date) => (
                <ReferenceLine
                  key={date}
                  x={date}
                  stroke="#E3001B"
                  strokeDasharray="3 3"
                  strokeWidth={1.5}
                  label={{ value: "⚡", fontSize: 12 }}
                />
              ))}

              <Area
                type="monotone"
                dataKey="review_count"
                name="Reviews"
                stroke="#003DA5"
                strokeWidth={2}
                fill="url(#reviewGrad)"
                dot={false}
              />
              <Area
                type="monotone"
                dataKey="complaint_count"
                name="Complaints"
                stroke="#E3001B"
                strokeWidth={2}
                fill="url(#complaintGrad)"
                dot={false}
              />
              <Area
                type="monotone"
                dataKey="moving_avg_7d"
                name="MA 7d"
                stroke="#F59E0B"
                strokeWidth={1.5}
                strokeDasharray="5 3"
                fill="none"
                dot={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Sentiment trend */}
      <div className="rounded-xl border bg-card p-5">
        <div className="flex items-center gap-2 mb-4">
          <h2 className="font-semibold">Average Sentiment &amp; Rating Over Time</h2>
        </div>
        <ResponsiveContainer width="100%" height={220}>
          <AreaChart data={trends ?? []} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
            <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(d) => d.slice(5)} />
            <YAxis tick={{ fontSize: 11 }} domain={[-1, 5]} />
            <Tooltip contentStyle={{ fontSize: 12, borderRadius: 8 }} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Area
              type="monotone"
              dataKey="avg_rating"
              name="Avg Rating"
              stroke="#10B981"
              strokeWidth={2}
              fill="none"
              dot={false}
            />
            <Area
              type="monotone"
              dataKey="avg_sentiment"
              name="Avg Sentiment"
              stroke="#8B5CF6"
              strokeWidth={2}
              fill="none"
              dot={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* Theme trend breakdown */}
      {Array.isArray(themeTrends) && themeTrends.length > 0 && (
        <div className="rounded-xl border bg-card p-5">
          <div className="flex items-center gap-2 mb-4">
            <h2 className="font-semibold">Theme Trends</h2>
            <span className="text-xs text-muted-foreground">sorted by priority score</span>
          </div>
          <div className="space-y-3">
            {(themeTrends as any[]).slice(0, 8).map((theme: any) => {
              const TrendIcon =
                theme.trend_direction === "rising" ? TrendingUp :
                theme.trend_direction === "declining" ? TrendingDown : Minus;
              return (
                <div
                  key={theme.theme_id}
                  className="flex items-center gap-4 py-2 border-b last:border-0"
                >
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="text-sm font-medium truncate">{theme.theme_name}</p>
                      {theme.is_emerging && (
                        <span className="text-xs text-orange-600 bg-orange-50 px-1.5 py-0.5 rounded-full border border-orange-100">
                          Emerging
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground mt-0.5">
                      {theme.review_count} reviews
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span
                      className={cn(
                        "text-xs px-2 py-0.5 rounded-full border font-medium",
                        priorityColor(theme.priority)
                      )}
                    >
                      {theme.priority ?? "—"}
                    </span>
                    <span
                      className={cn(
                        "flex items-center gap-1 text-xs font-medium",
                        trendColor(theme.trend_direction)
                      )}
                    >
                      <TrendIcon size={12} aria-hidden="true" />
                      {theme.trend_direction ?? "stable"}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

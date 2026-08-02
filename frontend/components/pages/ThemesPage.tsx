"use client";

import { useState } from "react";
import useSWR from "swr";
import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Legend,
} from "recharts";
import { fetchThemes, fetchAspects, fetchProducts } from "@/lib/api";
import { cn, priorityColor, sentimentColor, sentimentBg } from "@/lib/utils";

const PIE_COLORS = [
  "#E3001B", "#003DA5", "#F59E0B", "#10B981", "#8B5CF6",
  "#EC4899", "#06B6D4", "#84CC16", "#F97316", "#6366F1",
];

export function ThemesPage() {
  const { data: products } = useSWR("all-products", () => fetchProducts());
  const [productId, setProductId] = useState("");

  const activeId = productId || (products?.[0]?.id ?? "");

  const { data: themes, isLoading: themesLoading } = useSWR(
    activeId ? ["themes", activeId] : null,
    () => fetchThemes(activeId)
  );

  const { data: aspects } = useSWR(
    activeId ? ["aspects", activeId] : null,
    () => fetchAspects(activeId)
  );

  const pieData = (themes ?? []).slice(0, 10).map((t) => ({
    name: t.theme_name,
    value: t.review_count,
  }));

  const aspectBarData = (aspects ?? []).slice(0, 10).map((a) => ({
    name: a.aspect_name.replace("_", " "),
    positive: a.positive_count,
    neutral: a.neutral_count,
    negative: a.negative_count,
    score: Math.round(a.sentiment_score * 100),
  }));

  return (
    <div className="p-6 space-y-6">
      {/* Header + product selector */}
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Theme Analytics</h1>
          <p className="text-muted-foreground text-sm mt-1">
            Recurring issue clusters and aspect-level sentiment breakdown
          </p>
        </div>
        {(products ?? []).length > 0 && (
          <select
            value={activeId}
            onChange={(e) => setProductId(e.target.value)}
            className="border rounded-lg px-3 py-2 text-sm bg-card focus:outline-none focus:ring-2 focus:ring-havells-red/40"
            aria-label="Select product"
          >
            {(products ?? []).map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        )}
      </div>

      {!activeId ? (
        <div className="flex flex-col items-center justify-center py-20 text-muted-foreground gap-3">
          <p className="text-sm">No products found. Upload reviews first.</p>
        </div>
      ) : (
        <>
          {/* Theme distribution — pie + table */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Pie chart */}
            <div className="rounded-xl border bg-card p-5">
              <h2 className="font-semibold mb-4">Theme Distribution</h2>
              {themesLoading ? (
                <div className="h-64 flex items-center justify-center text-muted-foreground text-sm">
                  Loading…
                </div>
              ) : pieData.length === 0 ? (
                <div className="h-64 flex items-center justify-center text-muted-foreground text-sm">
                  No theme data yet
                </div>
              ) : (
                <ResponsiveContainer width="100%" height={260}>
                  <PieChart>
                    <Pie
                      data={pieData}
                      cx="50%"
                      cy="50%"
                      innerRadius={60}
                      outerRadius={100}
                      paddingAngle={2}
                      dataKey="value"
                    >
                      {pieData.map((_, index) => (
                        <Cell
                          key={`cell-${index}`}
                          fill={PIE_COLORS[index % PIE_COLORS.length]}
                        />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{ fontSize: 12, borderRadius: 8 }}
                      formatter={(val: number) => [val, "Reviews"]}
                    />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>

            {/* Theme table */}
            <div className="rounded-xl border bg-card overflow-hidden">
              <div className="px-4 py-3 border-b bg-muted/30">
                <h2 className="font-semibold text-sm">Theme Details</h2>
              </div>
              <div className="divide-y max-h-80 overflow-y-auto">
                {(themes ?? []).length === 0 ? (
                  <div className="px-4 py-8 text-center text-muted-foreground text-sm">
                    No themes discovered yet
                  </div>
                ) : (
                  (themes ?? []).map((theme, i) => (
                    <div key={theme.theme_name} className="px-4 py-3 flex items-center gap-3 hover:bg-muted/20">
                      <div
                        className="w-3 h-3 rounded-full shrink-0"
                        style={{ backgroundColor: PIE_COLORS[i % PIE_COLORS.length] }}
                        aria-hidden="true"
                      />
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium truncate">{theme.theme_name}</p>
                        <p className="text-xs text-muted-foreground">
                          {theme.review_count} reviews · {theme.percentage}%
                        </p>
                      </div>
                      <span
                        className={cn(
                          "text-xs px-2 py-0.5 rounded-full border font-medium shrink-0",
                          priorityColor(theme.priority)
                        )}
                      >
                        {theme.priority ?? "—"}
                      </span>
                      {theme.avg_sentiment !== null && (
                        <span
                          className={cn(
                            "text-xs font-medium shrink-0",
                            sentimentColor(
                              theme.avg_sentiment >= 0.5 ? "positive" :
                              theme.avg_sentiment >= 0 ? "neutral" :
                              "negative"
                            )
                          )}
                        >
                          {theme.avg_sentiment >= 0 ? "+" : ""}
                          {theme.avg_sentiment.toFixed(2)}
                        </span>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Aspect sentiment bar chart */}
          <div className="rounded-xl border bg-card p-5">
            <h2 className="font-semibold mb-4">Aspect Sentiment Breakdown</h2>
            <p className="text-xs text-muted-foreground mb-4">
              Per-aspect sentiment — shows exactly which product dimensions customers like or dislike.
            </p>
            {aspectBarData.length === 0 ? (
              <div className="h-48 flex items-center justify-center text-muted-foreground text-sm">
                No aspect data yet
              </div>
            ) : (
              <ResponsiveContainer width="100%" height={280}>
                <BarChart
                  data={aspectBarData}
                  margin={{ top: 5, right: 10, left: 0, bottom: 60 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis
                    dataKey="name"
                    tick={{ fontSize: 11 }}
                    angle={-35}
                    textAnchor="end"
                    interval={0}
                  />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip contentStyle={{ fontSize: 12, borderRadius: 8 }} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="positive" name="Positive" stackId="a" fill="#10B981" radius={[0, 0, 0, 0]} />
                  <Bar dataKey="neutral" name="Neutral" stackId="a" fill="#F59E0B" />
                  <Bar dataKey="negative" name="Negative" stackId="a" fill="#EF4444" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>

          {/* Aspect cards */}
          {(aspects ?? []).length > 0 && (
            <div>
              <h2 className="font-semibold mb-3">Detailed Aspect Analysis</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {(aspects ?? []).map((aspect) => (
                  <div
                    key={aspect.aspect_name}
                    className={cn(
                      "rounded-lg border p-4 space-y-3",
                      sentimentBg(aspect.sentiment)
                    )}
                  >
                    <div className="flex items-center justify-between">
                      <p className="font-medium text-sm capitalize">
                        {aspect.aspect_name.replace("_", " ")}
                      </p>
                      <span className={cn("text-xs font-semibold", sentimentColor(aspect.sentiment))}>
                        {aspect.sentiment.replace("_", " ")}
                      </span>
                    </div>
                    <div className="flex gap-0.5 h-2 rounded-full overflow-hidden">
                      {aspect.total_mentions > 0 && (
                        <>
                          <div
                            style={{ width: `${(aspect.positive_count / aspect.total_mentions) * 100}%` }}
                            className="bg-emerald-500"
                            title={`Positive: ${aspect.positive_count}`}
                          />
                          <div
                            style={{ width: `${(aspect.neutral_count / aspect.total_mentions) * 100}%` }}
                            className="bg-yellow-400"
                            title={`Neutral: ${aspect.neutral_count}`}
                          />
                          <div
                            style={{ width: `${(aspect.negative_count / aspect.total_mentions) * 100}%` }}
                            className="bg-red-500"
                            title={`Negative: ${aspect.negative_count}`}
                          />
                        </>
                      )}
                    </div>
                    <div className="flex items-center justify-between text-xs text-muted-foreground">
                      <span>{aspect.total_mentions} mentions</span>
                      <span>Confidence: {Math.round(aspect.confidence * 100)}%</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

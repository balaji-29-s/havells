"use client";

import { useState } from "react";
import useSWR from "swr";
import { FileText, Loader2, Calendar, AlertCircle } from "lucide-react";
import { fetchProducts } from "@/lib/api";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface SummaryResult {
  refused: boolean;
  product_name?: string;
  period_days?: number;
  summary?: string;
  review_stats?: {
    total: number;
    avg_rating: number | null;
    positive_count: number;
    negative_count: number;
  };
  themes?: Array<{ name: string; priority: string; count: number }>;
  recommendation_count?: number;
}

const DAYS_OPTIONS = [7, 14, 30, 60, 90];

export function ExecutiveSummaryPage() {
  const { data: products } = useSWR("all-products", () => fetchProducts());
  const [productId, setProductId] = useState("");
  const [days, setDays] = useState(30);
  const [isLoading, setIsLoading] = useState(false);
  const [result, setResult] = useState<SummaryResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const activeId = productId || (products?.[0]?.id ?? "");

  const generateSummary = async () => {
    if (!activeId) {
      setError("Please select a product first.");
      return;
    }
    setIsLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/executive-summary`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ product_id: activeId, days }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err?.detail ?? `HTTP ${res.status}`);
      }
      const data = await res.json();
      setResult(data);
    } catch (e: any) {
      setError(e.message ?? "Failed to generate summary");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Executive Summary</h1>
        <p className="text-muted-foreground text-sm mt-1">
          AI-generated management report grounded in customer review evidence
        </p>
      </div>

      {/* Controls */}
      <div className="flex items-center gap-3 flex-wrap">
        {/* Product selector */}
        {(products ?? []).length > 0 ? (
          <select
            value={activeId}
            onChange={(e) => {
              setProductId(e.target.value);
              setResult(null);
            }}
            className="border rounded-lg px-3 py-2 text-sm bg-card focus:outline-none focus:ring-2 focus:ring-havells-red/40"
            aria-label="Select product"
          >
            {(products ?? []).map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        ) : (
          <span className="text-sm text-muted-foreground">No products found</span>
        )}

        {/* Days selector */}
        <div
          className="flex gap-1 rounded-lg border bg-card p-1"
          role="group"
          aria-label="Select report period"
        >
          {DAYS_OPTIONS.map((d) => (
            <button
              key={d}
              onClick={() => setDays(d)}
              className={`px-3 py-1.5 text-sm rounded-md transition-colors ${
                days === d
                  ? "bg-havells-red text-white"
                  : "text-muted-foreground hover:text-foreground hover:bg-muted"
              }`}
              aria-pressed={days === d}
            >
              {d}d
            </button>
          ))}
        </div>

        <button
          onClick={generateSummary}
          disabled={isLoading || !activeId}
          className="flex items-center gap-2 px-5 py-2.5 bg-havells-red text-white text-sm font-medium rounded-lg disabled:opacity-40 hover:bg-red-700 transition-colors"
          aria-busy={isLoading}
        >
          {isLoading ? (
            <Loader2 size={14} className="animate-spin" aria-hidden="true" />
          ) : (
            <FileText size={14} aria-hidden="true" />
          )}
          {isLoading ? "Generating…" : "Generate Report"}
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 text-red-600 bg-red-50 border border-red-200 rounded-lg px-4 py-3 text-sm">
          <AlertCircle size={14} aria-hidden="true" />
          {error}
        </div>
      )}

      {/* Result */}
      {result && !result.refused && (
        <div className="space-y-4">
          {/* Stats row */}
          {result.review_stats && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                { label: "Total Reviews", value: result.review_stats.total.toLocaleString() },
                { label: "Avg Rating", value: result.review_stats.avg_rating ? `${result.review_stats.avg_rating.toFixed(1)}/5` : "—" },
                { label: "Positive Reviews", value: result.review_stats.positive_count.toLocaleString() },
                { label: "Negative Reviews", value: result.review_stats.negative_count.toLocaleString() },
              ].map((stat) => (
                <div key={stat.label} className="rounded-lg border bg-card p-3 text-center">
                  <p className="text-2xl font-bold">{stat.value}</p>
                  <p className="text-xs text-muted-foreground mt-0.5">{stat.label}</p>
                </div>
              ))}
            </div>
          )}

          {/* Summary report */}
          <div className="rounded-xl border bg-card p-6">
            <div className="flex items-center gap-2 mb-4 pb-3 border-b">
              <FileText size={16} className="text-havells-red" aria-hidden="true" />
              <div>
                <p className="font-semibold">{result.product_name ?? "Product Report"}</p>
                <p className="text-xs text-muted-foreground flex items-center gap-1 mt-0.5">
                  <Calendar size={10} aria-hidden="true" />
                  Last {result.period_days} days
                </p>
              </div>
              {result.recommendation_count !== undefined && (
                <span className="ml-auto text-xs text-muted-foreground">
                  {result.recommendation_count} recommendations pending
                </span>
              )}
            </div>
            <div className="prose prose-sm max-w-none">
              <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-foreground">
                {result.summary}
              </pre>
            </div>
          </div>

          {/* Top themes */}
          {result.themes && result.themes.length > 0 && (
            <div className="rounded-xl border bg-card p-5">
              <h3 className="font-semibold text-sm mb-3">Top Issues in Report</h3>
              <div className="space-y-2">
                {result.themes.map((t) => (
                  <div
                    key={t.name}
                    className="flex items-center justify-between text-sm py-1.5 border-b last:border-0"
                  >
                    <span>{t.name}</span>
                    <div className="flex items-center gap-3">
                      <span className="text-xs text-muted-foreground">
                        {t.count} reviews
                      </span>
                      <span
                        className={`text-xs px-2 py-0.5 rounded-full border font-medium ${
                          t.priority === "critical"
                            ? "bg-red-100 text-red-800 border-red-200"
                            : t.priority === "high"
                            ? "bg-orange-100 text-orange-800 border-orange-200"
                            : "bg-yellow-100 text-yellow-800 border-yellow-200"
                        }`}
                      >
                        {t.priority}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {result?.refused && (
        <div className="flex items-center gap-3 bg-orange-50 border border-orange-200 rounded-xl p-5 text-orange-800 text-sm">
          <AlertCircle size={18} aria-hidden="true" />
          <div>
            <p className="font-semibold">Insufficient Data</p>
            <p className="text-xs mt-0.5">
              Not enough review data to generate a reliable executive summary for
              this period. Upload more reviews and try again.
            </p>
          </div>
        </div>
      )}

      {!result && !isLoading && (
        <div className="flex flex-col items-center justify-center py-16 text-muted-foreground gap-3">
          <FileText size={36} aria-hidden="true" />
          <p className="text-sm text-center max-w-sm">
            Select a product and time period, then click Generate Report to create
            an evidence-grounded executive summary.
          </p>
        </div>
      )}
    </div>
  );
}

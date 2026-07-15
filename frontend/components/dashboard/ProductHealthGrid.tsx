"use client";

import { Star, AlertTriangle, TrendingUp, TrendingDown, Minus } from "lucide-react";
import { cn, trendColor } from "@/lib/utils";
import type { ProductHealthCard } from "@/lib/api";

interface ProductHealthGridProps {
  products: ProductHealthCard[];
}

export function ProductHealthGrid({ products }: ProductHealthGridProps) {
  if (products.length === 0) {
    return (
      <div className="rounded-xl border bg-card p-8 text-center text-muted-foreground text-sm">
        No products found.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
      {products.map((product) => (
        <ProductCard key={product.product_id} product={product} />
      ))}
    </div>
  );
}

function ProductCard({ product }: { product: ProductHealthCard }) {
  const health = product.health_score ?? 0;
  const healthColor =
    health >= 75 ? "text-emerald-600" :
    health >= 50 ? "text-yellow-600" :
    health >= 25 ? "text-orange-500" :
    "text-red-600";

  const healthBarColor =
    health >= 75 ? "bg-emerald-500" :
    health >= 50 ? "bg-yellow-500" :
    health >= 25 ? "bg-orange-500" :
    "bg-red-500";

  const TrendIcon =
    product.trend_direction === "rising" ? TrendingUp :
    product.trend_direction === "declining" ? TrendingDown :
    Minus;

  return (
    <div
      className="rounded-xl border bg-card p-4 space-y-3 hover:shadow-md transition-shadow"
      role="article"
      aria-label={`${product.product_name} health card`}
    >
      {/* Product name + category */}
      <div>
        <p className="font-semibold text-sm leading-tight">{product.product_name}</p>
        <p className="text-xs text-muted-foreground mt-0.5">{product.category}</p>
      </div>

      {/* Health score */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Health Score</span>
          <span className={cn("text-lg font-bold", healthColor)}>
            {product.health_score !== null ? Math.round(health) : "—"}
          </span>
        </div>
        <div
          className="w-full h-1.5 bg-muted rounded-full overflow-hidden"
          role="progressbar"
          aria-valuenow={health}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`Health score: ${Math.round(health)}%`}
        >
          <div
            className={cn("h-full rounded-full transition-all", healthBarColor)}
            style={{ width: `${health}%` }}
          />
        </div>
      </div>

      {/* Stats row */}
      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <span className="flex items-center gap-1">
          <Star size={11} className="text-yellow-400 fill-yellow-400" aria-hidden="true" />
          {product.avg_rating?.toFixed(1) ?? "—"}
        </span>
        <span>{product.review_count.toLocaleString()} reviews</span>
        <span
          className={cn("flex items-center gap-0.5 font-medium", trendColor(product.trend_direction))}
          aria-label={`Trend: ${product.trend_direction ?? "unknown"}`}
        >
          <TrendIcon size={11} aria-hidden="true" />
          {product.trend_direction ?? "—"}
        </span>
      </div>

      {/* Critical issues badge */}
      {product.critical_issue_count > 0 && (
        <div className="flex items-center gap-1.5 text-xs text-red-600 bg-red-50 border border-red-100 rounded-md px-2 py-1.5">
          <AlertTriangle size={11} aria-hidden="true" />
          <span>{product.critical_issue_count} critical issue{product.critical_issue_count > 1 ? "s" : ""}</span>
        </div>
      )}
    </div>
  );
}

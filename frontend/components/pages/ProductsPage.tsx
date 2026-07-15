"use client";

import { useState } from "react";
import useSWR from "swr";
import { Package, Search } from "lucide-react";
import { fetchProductHealth } from "@/lib/api";
import { ProductHealthGrid } from "@/components/dashboard/ProductHealthGrid";

const CATEGORIES = ["All", "Fans", "Water Heaters", "Mixers", "Lights", "Cables", "Switches"];

export function ProductsPage() {
  const [category, setCategory] = useState("All");
  const [search, setSearch] = useState("");

  const { data: products, isLoading } = useSWR(
    ["products", category],
    () => fetchProductHealth(category === "All" ? undefined : category),
    { refreshInterval: 60000 }
  );

  const filtered = (products ?? []).filter((p) =>
    p.product_name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Product Overview</h1>
        <p className="text-muted-foreground text-sm mt-1">
          Health scores, ratings, and issue counts across all Havells products
        </p>
      </div>

      {/* Filters */}
      <div className="flex items-center gap-3 flex-wrap">
        <div className="relative">
          <Search
            size={14}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search products…"
            className="pl-8 pr-4 py-2 text-sm rounded-lg border bg-card focus:outline-none focus:ring-2 focus:ring-havells-red/40 w-56"
            aria-label="Search products"
          />
        </div>

        <div
          className="flex gap-1 rounded-lg border bg-card p-1"
          role="group"
          aria-label="Filter by category"
        >
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              onClick={() => setCategory(cat)}
              className={`px-3 py-1.5 text-xs rounded-md transition-colors ${
                category === cat
                  ? "bg-havells-red text-white"
                  : "text-muted-foreground hover:text-foreground hover:bg-muted"
              }`}
              aria-pressed={category === cat}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      {/* Grid */}
      {isLoading ? (
        <div className="flex items-center justify-center py-20">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-havells-red" aria-label="Loading" />
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-muted-foreground gap-3">
          <Package size={32} aria-hidden="true" />
          <p className="text-sm">No products found. Upload reviews to populate product data.</p>
        </div>
      ) : (
        <ProductHealthGrid products={filtered} />
      )}
    </div>
  );
}

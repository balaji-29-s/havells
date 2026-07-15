"use client";

import { useState, useId } from "react";
import { Search, Filter, Loader2 } from "lucide-react";
import { searchEvidence } from "@/lib/api";
import { EvidenceCard } from "@/components/ui/EvidenceCard";
import type { EvidenceItem } from "@/lib/api";

const SENTIMENT_OPTIONS = [
  { value: "", label: "Any sentiment" },
  { value: "very_positive", label: "Very Positive" },
  { value: "positive", label: "Positive" },
  { value: "neutral", label: "Neutral" },
  { value: "negative", label: "Negative" },
  { value: "very_negative", label: "Very Negative" },
];

export function EvidenceExplorerPage() {
  const [query, setQuery] = useState("");
  const [sentiment, setSentiment] = useState("");
  const [minRating, setMinRating] = useState("");
  const [maxRating, setMaxRating] = useState("");
  const [results, setResults] = useState<EvidenceItem[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const searchId = useId();
  const sentimentId = useId();

  const handleSearch = async () => {
    if (!query.trim()) return;
    setIsLoading(true);
    setHasSearched(true);
    try {
      const filters: Record<string, unknown> = {};
      if (sentiment) filters.sentiment = sentiment;
      if (minRating) filters.min_rating = parseFloat(minRating);
      if (maxRating) filters.max_rating = parseFloat(maxRating);

      const evidence = await searchEvidence(query, filters, 30);
      setResults(evidence);
    } catch (e) {
      setResults([]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter") handleSearch();
  };

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Evidence Explorer</h1>
        <p className="text-muted-foreground text-sm mt-1">
          Hybrid semantic + keyword search over all customer reviews
        </p>
      </div>

      {/* Search bar */}
      <div className="rounded-xl border bg-card p-4 space-y-3">
        <div className="flex gap-3">
          <div className="flex-1 relative">
            <label htmlFor={searchId} className="sr-only">Search reviews</label>
            <Search
              size={16}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <input
              id={searchId}
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="e.g. motor noise problem, packaging damage, overheating…"
              className="w-full pl-9 pr-4 py-2.5 text-sm rounded-lg border bg-background focus:outline-none focus:ring-2 focus:ring-havells-red/40"
            />
          </div>
          <button
            onClick={handleSearch}
            disabled={!query.trim() || isLoading}
            className="px-5 py-2.5 bg-havells-red text-white text-sm font-medium rounded-lg disabled:opacity-40 hover:bg-red-700 transition-colors flex items-center gap-2"
          >
            {isLoading ? (
              <Loader2 size={14} className="animate-spin" aria-hidden="true" />
            ) : (
              <Search size={14} aria-hidden="true" />
            )}
            Search
          </button>
        </div>

        {/* Filters row */}
        <div className="flex items-center gap-3 flex-wrap">
          <Filter size={13} className="text-muted-foreground" aria-hidden="true" />

          <div>
            <label htmlFor={sentimentId} className="sr-only">Filter by sentiment</label>
            <select
              id={sentimentId}
              value={sentiment}
              onChange={(e) => setSentiment(e.target.value)}
              className="text-xs border rounded-md px-2 py-1.5 bg-background focus:outline-none focus:ring-1 focus:ring-havells-red/40"
            >
              {SENTIMENT_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </div>

          <div className="flex items-center gap-1.5 text-xs">
            <label htmlFor="min-rating" className="text-muted-foreground">Rating:</label>
            <input
              id="min-rating"
              type="number"
              min={1}
              max={5}
              step={0.5}
              value={minRating}
              onChange={(e) => setMinRating(e.target.value)}
              placeholder="min"
              className="w-14 text-xs border rounded-md px-2 py-1.5 bg-background focus:outline-none"
              aria-label="Minimum rating"
            />
            <span className="text-muted-foreground">–</span>
            <input
              id="max-rating"
              type="number"
              min={1}
              max={5}
              step={0.5}
              value={maxRating}
              onChange={(e) => setMaxRating(e.target.value)}
              placeholder="max"
              className="w-14 text-xs border rounded-md px-2 py-1.5 bg-background focus:outline-none"
              aria-label="Maximum rating"
            />
          </div>

          {(sentiment || minRating || maxRating) && (
            <button
              onClick={() => { setSentiment(""); setMinRating(""); setMaxRating(""); }}
              className="text-xs text-muted-foreground hover:text-foreground underline"
            >
              Clear filters
            </button>
          )}
        </div>
      </div>

      {/* Results */}
      {isLoading && (
        <div className="flex items-center justify-center py-12 gap-2 text-muted-foreground text-sm">
          <Loader2 size={16} className="animate-spin" aria-hidden="true" />
          Performing hybrid retrieval…
        </div>
      )}

      {!isLoading && hasSearched && results.length === 0 && (
        <div className="text-center py-12 text-muted-foreground text-sm">
          No evidence found for your query and filters. Try broader terms.
        </div>
      )}

      {!isLoading && results.length > 0 && (
        <div>
          <p className="text-sm text-muted-foreground mb-3">
            Found <strong>{results.length}</strong> supporting reviews (hybrid vector + BM25)
          </p>
          <div className="space-y-3" role="list" aria-label="Search results">
            {results.map((ev, i) => (
              <div key={ev.review_id} role="listitem">
                <EvidenceCard evidence={ev} rank={i + 1} />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

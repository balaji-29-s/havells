"use client";

import { Star, MapPin, Calendar, Tag } from "lucide-react";
import { cn, sentimentBg, sentimentColor, formatDate } from "@/lib/utils";
import type { EvidenceItem } from "@/lib/api";

interface EvidenceCardProps {
  evidence: EvidenceItem;
  rank?: number;
  highlight?: boolean;
}

export function EvidenceCard({ evidence, rank, highlight }: EvidenceCardProps) {
  const stars = evidence.rating ? Math.round(evidence.rating) : null;

  return (
    <article
      className={cn(
        "rounded-lg border p-4 space-y-3 transition-colors",
        highlight ? "border-havells-red/30 bg-red-50/30" : "bg-card",
        sentimentBg(evidence.sentiment)
      )}
      aria-label={`Review evidence ${rank ? `#${rank}` : ""}`}
    >
      {/* Header row */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2 flex-wrap">
          {rank && (
            <span className="text-xs font-mono text-muted-foreground">
              #{rank}
            </span>
          )}

          {/* Star rating */}
          {stars && (
            <div
              className="flex items-center gap-0.5"
              aria-label={`${stars} out of 5 stars`}
            >
              {Array.from({ length: 5 }).map((_, i) => (
                <Star
                  key={i}
                  size={12}
                  className={
                    i < stars ? "text-yellow-400 fill-yellow-400" : "text-gray-200"
                  }
                  aria-hidden="true"
                />
              ))}
            </div>
          )}

          {/* Sentiment badge */}
          {evidence.sentiment && (
            <span
              className={cn(
                "text-xs font-medium",
                sentimentColor(evidence.sentiment)
              )}
            >
              {evidence.sentiment.replace("_", " ")}
            </span>
          )}
        </div>

        {/* Relevance score */}
        <span className="text-xs text-muted-foreground shrink-0">
          {Math.round(evidence.relevance_score * 100)}% match
        </span>
      </div>

      {/* Review text */}
      <p className="text-sm leading-relaxed text-foreground">
        {evidence.text?.slice(0, 400)}
        {(evidence.text?.length ?? 0) > 400 && (
          <span className="text-muted-foreground">…</span>
        )}
      </p>

      {/* Meta row */}
      <div className="flex items-center gap-3 flex-wrap text-xs text-muted-foreground">
        {evidence.date && (
          <span className="flex items-center gap-1">
            <Calendar size={11} aria-hidden="true" />
            {formatDate(evidence.date)}
          </span>
        )}
        {evidence.location && (
          <span className="flex items-center gap-1">
            <MapPin size={11} aria-hidden="true" />
            {evidence.location}
          </span>
        )}
        {evidence.theme && (
          <span className="flex items-center gap-1">
            <Tag size={11} aria-hidden="true" />
            {evidence.theme}
          </span>
        )}
        {evidence.source && (
          <span className="uppercase tracking-wide text-[10px] font-medium bg-muted px-1.5 py-0.5 rounded">
            {evidence.source}
          </span>
        )}
        <span className="ml-auto text-[10px] font-mono text-muted-foreground/60">
          {evidence.retrieval_method}
        </span>
      </div>

      {/* Aspect chips */}
      {evidence.aspects && Object.keys(evidence.aspects).length > 0 && (
        <div className="flex flex-wrap gap-1.5 pt-1">
          {Object.entries(evidence.aspects)
            .slice(0, 5)
            .map(([aspect, sentiment]) => (
              <span
                key={aspect}
                className={cn(
                  "text-xs px-2 py-0.5 rounded-full border",
                  sentimentBg(sentiment)
                )}
              >
                {aspect.replace("_", " ")}: {sentiment.replace("_", " ")}
              </span>
            ))}
        </div>
      )}
    </article>
  );
}

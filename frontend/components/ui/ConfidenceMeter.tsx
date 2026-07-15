"use client";

import { cn, confidenceColor } from "@/lib/utils";

interface ConfidenceMeterProps {
  confidence: number;        // 0.0 – 1.0
  label: string;             // "high" | "medium" | "low" | "very_low"
  showComponents?: boolean;
  components?: Record<string, number>;
}

export function ConfidenceMeter({
  confidence,
  label,
  showComponents = false,
  components,
}: ConfidenceMeterProps) {
  const pct = Math.round(confidence * 100);

  const barColor =
    pct >= 80 ? "bg-emerald-500" :
    pct >= 50 ? "bg-yellow-500" :
    pct >= 30 ? "bg-orange-500" :
    "bg-red-500";

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-sm">
        <span className="font-medium">Confidence</span>
        <span className={cn("font-bold", confidenceColor(label))}>
          {pct}% — {label.replace("_", " ").toUpperCase()}
        </span>
      </div>

      {/* Progress bar */}
      <div
        className="w-full h-2 bg-muted rounded-full overflow-hidden"
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={`Confidence: ${pct}%`}
      >
        <div
          className={cn("h-full rounded-full transition-all duration-500", barColor)}
          style={{ width: `${pct}%` }}
        />
      </div>

      {/* Component breakdown */}
      {showComponents && components && (
        <div className="grid grid-cols-2 gap-1 pt-1">
          {Object.entries(components).map(([key, val]) => (
            <div key={key} className="flex items-center justify-between text-xs text-muted-foreground">
              <span>{key.replace(/_/g, " ")}</span>
              <span className="font-medium">{Math.round(val * 100)}%</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

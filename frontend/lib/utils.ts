import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/**
 * Map sentiment label to Tailwind color class.
 */
export function sentimentColor(sentiment: string | null): string {
  switch (sentiment) {
    case "very_positive":  return "text-emerald-600";
    case "positive":       return "text-green-500";
    case "neutral":        return "text-yellow-500";
    case "negative":       return "text-orange-500";
    case "very_negative":  return "text-red-600";
    default:               return "text-gray-400";
  }
}

export function sentimentBg(sentiment: string | null): string {
  switch (sentiment) {
    case "very_positive":  return "bg-emerald-50 border-emerald-200";
    case "positive":       return "bg-green-50 border-green-200";
    case "neutral":        return "bg-yellow-50 border-yellow-200";
    case "negative":       return "bg-orange-50 border-orange-200";
    case "very_negative":  return "bg-red-50 border-red-200";
    default:               return "bg-gray-50 border-gray-200";
  }
}

/**
 * Map priority label to badge variant color.
 */
export function priorityColor(priority: string | null): string {
  switch (priority?.toLowerCase()) {
    case "critical": return "bg-red-100 text-red-800 border-red-200";
    case "high":     return "bg-orange-100 text-orange-800 border-orange-200";
    case "medium":   return "bg-yellow-100 text-yellow-800 border-yellow-200";
    case "low":      return "bg-green-100 text-green-800 border-green-200";
    default:         return "bg-gray-100 text-gray-800 border-gray-200";
  }
}

export function trendIcon(direction: string | null): string {
  switch (direction) {
    case "rising":    return "↑";
    case "declining": return "↓";
    case "stable":    return "→";
    default:          return "—";
  }
}

export function trendColor(direction: string | null): string {
  switch (direction) {
    case "rising":    return "text-red-500";    // Rising issues = bad
    case "declining": return "text-green-500";   // Declining issues = good
    case "stable":    return "text-yellow-500";
    default:          return "text-gray-400";
  }
}

export function confidenceColor(label: string): string {
  switch (label) {
    case "high":     return "text-emerald-600";
    case "medium":   return "text-yellow-600";
    case "low":      return "text-orange-500";
    case "very_low": return "text-red-500";
    default:         return "text-gray-400";
  }
}

export function formatScore(score: number): string {
  return Math.round(score * 100).toString();
}

export function formatDate(dateStr: string | null): string {
  if (!dateStr) return "—";
  try {
    return new Date(dateStr).toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  } catch {
    return dateStr;
  }
}

/**
 * API client — typed wrapper for all Havells Insight OS backend endpoints.
 * All errors are handled and re-thrown with descriptive messages.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const API_V1 = `${API_BASE}/api/v1`;

// ─── Types ────────────────────────────────────────────────────────

export interface DashboardOverview {
  total_reviews: number;
  total_products: number;
  avg_health_score: number | null;
  critical_issues: number;
  emerging_issues: number;
  resolved_issues: number;
  reviews_today: number;
  avg_rating: number | null;
  top_products: ProductHealthCard[];
  recent_critical_themes: ThemeDistribution[];
  system_status: string;
}

export interface ProductHealthCard {
  product_id: string;
  product_name: string;
  category: string;
  health_score: number | null;
  avg_rating: number | null;
  review_count: number;
  critical_issue_count: number;
  trend_direction: string | null;
  top_issue: string | null;
}

export interface ThemeDistribution {
  theme_name: string;
  review_count: number;
  percentage: number;
  priority: string | null;
  avg_sentiment: number | null;
  trend_direction: string | null;
}

export interface AspectSentimentBreakdown {
  aspect_name: string;
  sentiment: string;
  sentiment_score: number;
  positive_count: number;
  negative_count: number;
  neutral_count: number;
  total_mentions: number;
  confidence: number;
}

export interface TrendDataPoint {
  date: string;
  review_count: number;
  complaint_count: number;
  avg_sentiment: number | null;
  avg_rating: number | null;
  moving_avg_7d: number | null;
  is_spike: boolean;
}

export interface PriorityIssue {
  rank: number;
  theme_id: string;
  theme_name: string;
  product_name: string;
  priority: string;
  priority_score: number;
  review_count: number;
  trend_direction: string | null;
  avg_sentiment: number | null;
  recommendation: string | null;
}

export interface EvidenceItem {
  review_id: string;
  text: string | null;
  rating: number | null;
  date: string | null;
  product_id: string;
  theme: string | null;
  aspects: Record<string, string> | null;
  sentiment: string | null;
  sentiment_score: number | null;
  source: string | null;
  location: string | null;
  relevance_score: number;
  retrieval_method: string;
}

export interface QueryResponse {
  answer: string;
  confidence: number;
  confidence_label: string;
  confidence_components: Record<string, number>;
  evidence: EvidenceItem[];
  evidence_count: number;
  query_type: string;
  refused: boolean;
  refusal_reason: string | null;
  is_grounded: boolean;
  grounding_score: number;
  llm_tokens_used: number | null;
  trace_id: string | null;
}

export interface QueryFilters {
  product_id?: string;
  theme?: string;
  sentiment?: string;
  min_rating?: number;
  max_rating?: number;
  start_date?: string;
  end_date?: string;
  language?: string;
}

export interface HealthStatus {
  status: string;
  checks: Record<string, { status: string; latency_ms?: number; error?: string }>;
  service: string;
  version: string;
}

// ─── Fetch Helper ─────────────────────────────────────────────────

async function apiFetch<T>(
  url: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    ...options,
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({}));
    throw new Error(
      errorBody?.detail || `API error ${response.status}: ${response.statusText}`
    );
  }

  return response.json();
}

// ─── Dashboard ────────────────────────────────────────────────────

export async function fetchDashboardOverview(): Promise<DashboardOverview> {
  return apiFetch<DashboardOverview>(`${API_V1}/dashboard/overview`);
}

export async function fetchProductHealth(
  category?: string
): Promise<ProductHealthCard[]> {
  const params = category ? `?category=${encodeURIComponent(category)}` : "";
  return apiFetch<ProductHealthCard[]>(`${API_V1}/dashboard/products${params}`);
}

export async function fetchPriorityIssues(
  limit = 20,
  productId?: string
): Promise<PriorityIssue[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (productId) params.set("product_id", productId);
  return apiFetch<PriorityIssue[]>(`${API_V1}/dashboard/priority-issues?${params}`);
}

// ─── Trends ───────────────────────────────────────────────────────

export async function fetchTrends(
  productId: string,
  days = 30
): Promise<TrendDataPoint[]> {
  return apiFetch<TrendDataPoint[]>(
    `${API_V1}/trends/${productId}?days=${days}`
  );
}

export async function fetchThemeTrends(productId: string) {
  return apiFetch(`${API_V1}/trends/${productId}/themes`);
}

// ─── Themes & Aspects ─────────────────────────────────────────────

export async function fetchThemes(
  productId: string,
  priority?: string
): Promise<ThemeDistribution[]> {
  const params = priority ? `?priority=${priority}` : "";
  return apiFetch<ThemeDistribution[]>(`${API_V1}/themes/${productId}${params}`);
}

export async function fetchAspects(
  productId: string
): Promise<AspectSentimentBreakdown[]> {
  return apiFetch<AspectSentimentBreakdown[]>(
    `${API_V1}/themes/${productId}/aspects`
  );
}

// ─── Query ────────────────────────────────────────────────────────

export async function submitQuery(
  query: string,
  filters: QueryFilters = {},
  sessionId?: string,
  topK = 20
): Promise<QueryResponse> {
  return apiFetch<QueryResponse>(`${API_V1}/query`, {
    method: "POST",
    body: JSON.stringify({
      query,
      filters,
      session_id: sessionId,
      top_k: topK,
    }),
  });
}

// ─── Evidence ─────────────────────────────────────────────────────

export async function searchEvidence(
  query: string,
  filters: QueryFilters = {},
  topK = 20
): Promise<EvidenceItem[]> {
  return apiFetch<EvidenceItem[]>(`${API_V1}/evidence/search`, {
    method: "POST",
    body: JSON.stringify({ query, filters, top_k: topK }),
  });
}

// ─── Products ─────────────────────────────────────────────────────

export interface Product {
  id: string;
  name: string;
  category: string;
  sub_category: string | null;
  sku: string | null;
  description: string | null;
  health_score: number | null;
  avg_rating: number | null;
  review_count: number;
  critical_issue_count: number;
}

export interface ProductCreate {
  name: string;
  category: string;
  sub_category?: string;
  sku?: string;
  description?: string;
}

export interface UploadResponse {
  success: boolean;
  message: string;
  trace_id: string;
  processed: number;
  spam: number;
  duplicates: number;
  translated: number;
  review_ids: string[];
}

export async function fetchProducts(category?: string): Promise<Product[]> {
  const params = category ? `?category=${encodeURIComponent(category)}` : "";
  return apiFetch<Product[]>(`${API_V1}/products${params}`);
}

export async function createProduct(data: ProductCreate): Promise<Product> {
  return apiFetch<Product>(`${API_V1}/products`, {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function uploadCsvReviews(
  productId: string,
  file: File
): Promise<UploadResponse> {
  const form = new FormData();
  form.append("product_id", productId);
  form.append("file", file);

  const response = await fetch(`${API_V1}/reviews/upload/csv`, {
    method: "POST",
    body: form,
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err?.detail || `Upload failed: ${response.status}`);
  }
  return response.json();
}

// ─── Health ───────────────────────────────────────────────────────

export async function fetchHealth(): Promise<HealthStatus> {
  return apiFetch<HealthStatus>(`${API_BASE}/health/detailed`);
}

export async function fetchAgentMetrics(hours = 24) {
  return apiFetch(`${API_BASE}/health/metrics?hours=${hours}`);
}

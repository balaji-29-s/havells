# API Documentation — Havells Insight OS

Base URL: `http://localhost:8000/api/v1`

Interactive docs: `http://localhost:8000/docs` (Swagger UI)

All requests and responses use JSON. All IDs are UUIDs.

---

## Products

### POST /products
Create a new product.

**Request**
```json
{
  "name": "Havells Stealth Air 1200mm Fan",
  "category": "Fans",
  "sub_category": "Ceiling Fans",
  "sku": "FAN-STEALTH-1200",
  "description": "Energy-efficient BLDC motor ceiling fan"
}
```

**Response** `201`
```json
{
  "id": "00000000-0000-0000-0000-000000000001",
  "name": "Havells Stealth Air 1200mm Fan",
  "category": "Fans",
  "sub_category": "Ceiling Fans",
  "sku": "FAN-STEALTH-1200",
  "health_score": null,
  "avg_rating": null,
  "review_count": 0,
  "critical_issue_count": 0
}
```

### GET /products
List all products. Optional query params: `category`, `limit`, `offset`.

### GET /products/{product_id}
Get a single product by UUID.

### PUT /products/{product_id}
Update product name, category, or description.

---

## Reviews

### POST /reviews/upload
Upload one or more reviews for processing. Triggers the full 9-stage pipeline asynchronously.

**Request**
```json
{
  "product_id": "00000000-0000-0000-0000-000000000001",
  "reviews": [
    {
      "product_id": "00000000-0000-0000-0000-000000000001",
      "text": "The fan motor is making a loud grinding noise after just 2 months of use. Very disappointed with this product.",
      "rating": 2,
      "source": "amazon",
      "location": "Mumbai",
      "review_date": "2024-05-01T00:00:00"
    }
  ]
}
```

**Response** `202`
```json
{
  "success": true,
  "message": "Received 1 reviews. Processing pipeline started.",
  "trace_id": "abc123-...",
  "processed": 0,
  "spam": 0,
  "duplicates": 0,
  "translated": 0,
  "review_ids": []
}
```
Processing is async. Use the trace_id to monitor progress in agent logs.

### POST /reviews/upload/csv
Upload a CSV file. Form fields: `product_id` (UUID), `file` (CSV).

Required CSV columns: `text`
Optional: `rating`, `date`, `source`, `location`, `reviewer_id`

### GET /reviews/{review_id}
Get a fully processed review with themes, aspects, sentiment.

### GET /reviews/
List reviews. Query params: `product_id`, `status`, `limit`, `offset`.

---

## Query (Ask AI)

### POST /query
Ask a product intelligence question. Returns a grounded answer.

**Request**
```json
{
  "query": "What are the top 3 issues with the Havells fan in the last 30 days?",
  "filters": {
    "product_id": "00000000-0000-0000-0000-000000000001",
    "min_rating": 1,
    "max_rating": 3
  },
  "session_id": "optional-session-uuid",
  "top_k": 20
}
```

**Response** `200`
```json
{
  "answer": "Based on 18 reviews, the top 3 issues are: 1) Motor noise [Review 1, 3, 7]...",
  "confidence": 0.82,
  "confidence_label": "high",
  "confidence_components": {
    "retrieval_quality": 0.89,
    "citation_coverage": 0.85,
    "theme_confidence": 0.78,
    "aspect_confidence": 0.76
  },
  "evidence": [...],
  "evidence_count": 18,
  "query_type": "product_query",
  "refused": false,
  "refusal_reason": null,
  "is_grounded": true,
  "grounding_score": 0.87,
  "llm_tokens_used": 1240,
  "trace_id": "def456-..."
}
```

**Refused response** (when evidence is insufficient)
```json
{
  "answer": "I don't have sufficient evidence to answer this question.",
  "confidence": 0.0,
  "refused": true,
  "refusal_reason": "insufficient_evidence",
  "evidence_count": 1
}
```

#### Available `filters`
| Field | Type | Description |
|---|---|---|
| `product_id` | UUID | Filter to a specific product |
| `category` | string | Filter by product category |
| `theme` | string | Filter by theme name |
| `sentiment` | string | `positive`, `negative`, `neutral`, `very_positive`, `very_negative` |
| `min_rating` | float 1–5 | Minimum star rating |
| `max_rating` | float 1–5 | Maximum star rating |
| `start_date` | datetime | Reviews after this date |
| `end_date` | datetime | Reviews before this date |
| `language` | string | ISO 639-1 language code |

---

## Dashboard

### GET /dashboard/overview
Returns all KPIs for the main dashboard. Cached for 5 minutes.

**Response**
```json
{
  "total_reviews": 4521,
  "total_products": 12,
  "avg_health_score": 67.4,
  "critical_issues": 3,
  "emerging_issues": 2,
  "resolved_issues": 5,
  "reviews_today": 47,
  "avg_rating": 3.6,
  "top_products": [...],
  "recent_critical_themes": [...],
  "system_status": "operational"
}
```

### GET /dashboard/products
All product health cards. Optional: `?category=Fans`

### GET /dashboard/priority-issues
Issues ranked by business priority score. Optional: `?limit=20&product_id=uuid`

---

## Trends

### GET /trends/{product_id}
Daily trend data — review volume, complaints, sentiment, moving averages, spike flags.

Query params: `?days=30` (7–365)

**Response**
```json
[
  {
    "date": "2024-05-01",
    "review_count": 12,
    "complaint_count": 8,
    "avg_sentiment": -0.42,
    "avg_rating": 2.3,
    "moving_avg_7d": 10.5,
    "is_spike": false
  }
]
```

### GET /trends/{product_id}/themes
Per-theme trend breakdown. Returns trend direction, velocity, emerging flag.

---

## Themes

### GET /themes/{product_id}
All discovered themes for a product. Optional: `?priority=critical&limit=20`

**Response**
```json
[
  {
    "theme_name": "Noise & Vibration",
    "review_count": 234,
    "percentage": 31.4,
    "priority": "critical",
    "avg_sentiment": -0.71,
    "trend_direction": "rising"
  }
]
```

### GET /themes/{product_id}/aspects
Aspect-level sentiment breakdown (motor, noise, packaging, etc.)

**Response**
```json
[
  {
    "aspect_name": "motor",
    "sentiment": "negative",
    "sentiment_score": -0.52,
    "positive_count": 14,
    "negative_count": 89,
    "neutral_count": 12,
    "total_mentions": 115,
    "confidence": 0.81
  }
]
```

---

## Evidence

### POST /evidence/search
Hybrid search (vector + BM25 + metadata) over all customer reviews.

**Request**
```json
{
  "query": "motor making grinding noise overheating",
  "filters": { "product_id": "uuid" },
  "top_k": 20
}
```

**Response** — array of `EvidenceItem`:
```json
[
  {
    "review_id": "uuid",
    "text": "The motor is making a terrible grinding noise...",
    "rating": 2.0,
    "date": "2024-05-01T00:00:00",
    "product_id": "uuid",
    "theme": "Noise & Vibration",
    "aspects": { "motor": "negative", "noise": "very_negative" },
    "sentiment": "very_negative",
    "sentiment_score": -0.87,
    "source": "amazon",
    "location": "Mumbai",
    "relevance_score": 0.93,
    "retrieval_method": "hybrid"
  }
]
```

### GET /evidence/{review_id}
Full detail for a single review including raw text, translation, all aspects.

---

## Executive Summary

### POST /executive-summary
Generate an AI management report grounded in review evidence.

**Request**
```json
{
  "product_id": "uuid",
  "days": 30
}
```

**Response**
```json
{
  "refused": false,
  "product_name": "Havells Stealth Air 1200mm Fan",
  "period_days": 30,
  "summary": "## Executive Summary: Havells Stealth Air...\n\n### Critical Issues...",
  "review_stats": {
    "total": 312,
    "avg_rating": 2.8,
    "positive_count": 89,
    "negative_count": 178
  },
  "themes": [...],
  "recommendation_count": 4,
  "llm_tokens_used": 1850
}
```

---

## Health

### GET /health
Liveness probe. Returns `200 OK` if the service is running.

### GET /health/detailed
Full dependency check — PostgreSQL, Redis, ChromaDB.

### GET /health/metrics
Agent performance metrics for the last N hours. Query param: `?hours=24`

```json
{
  "period_hours": 24,
  "agents": [
    {
      "agent": "ingestion_agent",
      "total_runs": 142,
      "success_rate": 98.6,
      "refusal_rate": 0.7,
      "error_rate": 0.7,
      "avg_latency_ms": 234,
      "avg_confidence": 0.0,
      "total_tokens": 0,
      "grounding_rate": 0.0
    },
    {
      "agent": "query_agent",
      "total_runs": 38,
      "success_rate": 94.7,
      "refusal_rate": 5.3,
      "error_rate": 0.0,
      "avg_latency_ms": 1840,
      "avg_confidence": 0.76,
      "total_tokens": 47200,
      "grounding_rate": 91.2
    }
  ],
  "hallucination_safeguards": "active"
}
```

---

## Error Responses

All errors follow this format:

```json
{
  "detail": "Human-readable error message",
  "path": "/api/v1/query"
}
```

| Status | Meaning |
|---|---|
| 400 | Bad request — validation failed |
| 404 | Resource not found |
| 409 | Conflict (e.g. duplicate SKU) |
| 422 | Unprocessable entity — schema error |
| 500 | Internal server error |

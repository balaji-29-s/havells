# Architecture — Havells Insight OS

## System Overview

Havells Insight OS is a multi-agent AI platform built on an evidence-first architecture. No answer is generated without retrieved evidence. Every claim references real customer reviews. The system refuses to answer when evidence is insufficient.

---

## Pipeline Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        INGESTION LAYER                          │
│                                                                 │
│  CSV / JSON Upload                                              │
│       ↓                                                         │
│  [1] Ingestion Agent                                            │
│      • Validate (min length, product_id required)               │
│      • Normalize (unicode, encoding, emoji)                     │
│      • Clean (HTML, URLs, repeated punctuation)                 │
│      • Spam Detection (pattern + heuristic scoring)             │
│      • Language Detection (langdetect)                          │
│      • Translation (Google Translate if not English)            │
│      • Persist to PostgreSQL (status=PENDING)                   │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                      ENRICHMENT LAYER                           │
│                                                                 │
│  [2] Metadata Agent                                             │
│      • Normalize location names                                 │
│      • Validate rating range                                    │
│      • Extract implicit dates                                   │
│                                                                 │
│  [3] Theme Discovery Agent                                      │
│      • BERTopic topic modeling (UMAP + HDBSCAN)                 │
│      • Hierarchical Havells theme taxonomy                      │
│      • Confidence scoring per topic                             │
│      • Persist to themes table                                  │
│                                                                 │
│  [4] Aspect Sentiment Agent                                     │
│      • 14-aspect taxonomy (motor, noise, packaging…)            │
│      • Sentence-level aspect extraction                         │
│      • RoBERTa sentiment per aspect                             │
│      • Persist to aspects table                                 │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                      KNOWLEDGE LAYER                            │
│                                                                 │
│  [5] Embedding Agent                                            │
│      • Sentence Transformers (all-MiniLM-L6-v2)                 │
│      • Batch encode (64 reviews/batch)                          │
│      • L2-normalize for cosine similarity                       │
│      • Upsert to ChromaDB (review + theme collections)          │
│      • Update review.status → PROCESSED                         │
│                                                                 │
│  [6] Trend Agent                                                │
│      • Daily aggregation (complaint count, avg sentiment)       │
│      • 7-day and 30-day moving averages                         │
│      • Statistical spike detection (μ + 2σ threshold)          │
│      • Linear regression trend direction + velocity             │
│      • Persist TrendMetric records                              │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                    INTELLIGENCE LAYER                           │
│                                                                 │
│  [7] Business Impact Agent                                      │
│      • Priority Score = weighted(frequency, trend,              │
│                          rating_impact, confidence, recency)    │
│      • Classifies: Critical ≥0.75 / High ≥0.50 /               │
│                    Medium ≥0.25 / Low <0.25                     │
│      • Updates Theme.priority + Theme.priority_score            │
│                                                                 │
│  Health Score Service                                           │
│      • Product-level health score (0–100)                       │
│      • Penalises critical/high issues                           │
│      • Rewards high ratings and declining trends                │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                       QUERY LAYER                               │
│                                                                 │
│  Question Planner                                               │
│      • Classifies query type via Gemini                         │
│      • Types: trend | comparison | product |                    │
│               theme | recommendation | summary | evidence       │
│                                                                 │
│  [8] Evidence Retrieval Agent                                   │
│      • Dense: vector similarity (ChromaDB cosine)               │
│      • Sparse: BM25 keyword (rank-bm25)                         │
│      • Metadata filter (product, sentiment, rating, date)       │
│      • Reciprocal Rank Fusion (vector 60% + BM25 40%)           │
│      • Returns top-K ranked evidence with scores                │
│                                                                 │
│  GATE: Minimum 3 evidence reviews required                      │
│      → If < 3: return "I don't have sufficient evidence."       │
│                                                                 │
│  [9] Grounding Agent                                            │
│      • Query relevance check (keyword overlap)                  │
│      • Claim-by-claim validation against evidence               │
│      • Hallucination detection (invented statistics)            │
│      • Grounding score computation                              │
│      → If not grounded: refuse and explain                      │
│                                                                 │
│  Gemini Reasoning (gemini-1.5-pro, temp=0.1)                   │
│      • System prompt enforces citation requirement              │
│      • Evidence-aware prompt construction                       │
│                                                                 │
│  [10] Confidence Agent                                          │
│      • Retrieval quality (top-5 relevance scores)               │
│      • Citation coverage (evidence vs answer length)            │
│      • Theme confidence (BERTopic scores)                       │
│      • Aspect confidence (sentiment model scores)               │
│      • Weighted combination → 0.0–1.0 score                     │
│                                                                 │
│  [11] Recommendation Agent                                      │
│      • Gemini generates concrete action recommendations         │
│      • Structured output: TITLE / ISSUE / ACTION /              │
│        EXPECTED_IMPACT / CATEGORY / PRIORITY                    │
│      • Persisted to recommendations table with citations        │
│                                                                 │
│  [12] Executive Summary Agent                                   │
│      • Aggregates all intelligence per product                  │
│      • Gemini writes structured management report               │
│      • Refuses when < 3 reviews in period                       │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                     PRESENTATION LAYER                          │
│                                                                 │
│  Next.js 15 Dashboard                                           │
│      • Dashboard — KPIs, health cards, priority issues          │
│      • Product Overview — per-product health grid               │
│      • Theme Analytics — pie chart + aspect sentiment bars      │
│      • Trend Analytics — area charts, spike markers             │
│      • Evidence Explorer — hybrid search UI                     │
│      • Ask AI — grounded Q&A with evidence panel                │
│      • Executive Summary — AI management reports                │
│      • System Health — agent metrics, infra status              │
└─────────────────────────────────────────────────────────────────┘
```

---

## Storage Architecture

```
PostgreSQL (relational analytics)
├── products          — product catalog + health scores
├── reviews           — cleaned reviews + all extracted fields
├── themes            — BERTopic clusters + priority
├── aspects           — per-aspect sentiment aggregates
├── trend_metrics     — daily time-series per product/theme
├── citations         — evidence links (answer → review)
├── recommendations   — actionable recommendations
└── agent_logs        — full audit trail for every agent run

ChromaDB (vector store)
├── review_embeddings — all-MiniLM-L6-v2 embeddings + metadata
└── theme_embeddings  — theme text embeddings

Redis (cache + session)
├── dashboard:overview       TTL 5m
├── query:{hash}             TTL 30m
├── conversation:{session}   TTL 2h
└── rate limiting keys
```

---

## Agent Dependency Graph

```
Ingestion Agent
    └─→ Metadata Agent
            └─→ Theme Discovery Agent
                    └─→ Aspect Sentiment Agent
                                └─→ Embedding Agent
                                        └─→ Trend Agent
                                                └─→ Business Impact Agent
                                                        └─→ Recommendation Agent
                                                                └─→ Health Score Service

Query path (parallel to above):
Evidence Retrieval Agent → Grounding Agent → Gemini → Confidence Agent
```

---

## Key Design Decisions

**Evidence-first architecture**
The retrieval agent always runs before the reasoning LLM. The grounding agent validates the LLM output after generation. The confidence agent scores the final answer. Three independent quality gates.

**Reciprocal Rank Fusion**
Combines dense (semantic) and sparse (keyword) retrieval without requiring a cross-encoder. Vector search catches semantically similar reviews even with different wording. BM25 catches exact keyword matches. RRF merges both ranked lists.

**Low temperature LLM (0.1)**
Gemini is configured at temperature=0.1 — near deterministic. This reduces hallucination risk substantially compared to the default (1.0). Combined with the grounding validator, factual consistency is very high.

**Aspect over overall sentiment**
A review saying "great packaging but terrible motor" has overall sentiment of "mixed". The Aspect Sentiment Agent extracts `packaging: positive` and `motor: very_negative` — far more useful for product decisions.

**BERTopic over LDA**
BERTopic uses transformer embeddings + UMAP dimensionality reduction + HDBSCAN clustering. It produces coherent, human-readable topics and correctly identifies outliers (noise cluster). LDA produces bag-of-words topics that are harder to interpret.

**Structured Gemini prompts**
Recommendation Agent uses a strict `TITLE: / ISSUE: / ACTION: / EXPECTED_IMPACT:` output format. This makes the output parseable without a second LLM call.

---

## Hallucination Prevention — Three Gates

```
Gate 1 (pre-generation): Evidence count check
  → Fewer than 3 supporting reviews? Refuse immediately.

Gate 2 (post-generation): Grounding validation
  → Does each claim appear in evidence? No? Refuse.
  → Are there invented statistics not in evidence? Yes? Refuse.

Gate 3 (scoring): Confidence calibration
  → Low retrieval quality? Low confidence label shown to user.
  → All components transparent to user via confidence_components.
```

---

## Observability

Every agent run is logged to `agent_logs` with:
- Agent name + version
- Trace ID (links all agents in one pipeline run)
- Status (success / refused / failed)
- Latency in ms
- LLM tokens used
- Confidence score
- Is grounded flag
- Error message if failed

The `/health/metrics` endpoint aggregates this into per-agent success rates, grounding rates, latency P50, and token usage.

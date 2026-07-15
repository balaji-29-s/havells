# Havells Insight OS
## Enterprise Multi-Agent Customer Intelligence Platform

---

## Overview

Havells Insight OS is a production-grade agentic AI platform that transforms raw customer reviews into trustworthy, evidence-grounded business intelligence. It is designed for deployment at enterprise scale — not a prototype, not a demo.

Every answer is grounded in retrieved evidence. Every claim references supporting reviews. The system refuses to answer when evidence is insufficient.

---

## Architecture

```
Review Upload
     ↓
Validation & Normalization
     ↓
Cleaning & Deduplication
     ↓
Spam Detection
     ↓
Language Detection & Translation
     ↓
Theme Discovery (BERTopic)
     ↓
Aspect-Level Sentiment Analysis
     ↓
Embedding Generation (Sentence Transformers)
     ↓
Metadata Extraction
     ↓
Vector Storage (ChromaDB)
     ↓
Analytics Storage (PostgreSQL)
     ↓
Knowledge Layer
     ↓
Question Planner (Query Classification)
     ↓
Hybrid Retrieval (Vector + BM25 + Metadata + Date)
     ↓
Grounding Validation
     ↓
Reasoning (Gemini)
     ↓
Confidence Calculation
     ↓
Recommendation Generation
     ↓
Executive Summary
     ↓
Dashboard (Next.js 15)
```

---

## Agents

| Agent | Responsibility |
|---|---|
| Review Ingestion Agent | Validate, normalize, clean, deduplicate, spam detect, translate |
| Theme Discovery Agent | Extract recurring issues, hierarchical themes, confidence |
| Aspect Sentiment Agent | Per-aspect sentiment (motor, noise, packaging, etc.) |
| Metadata Agent | Extract product, category, rating, language, date, location |
| Embedding Agent | Generate and store review/theme embeddings |
| Trend Agent | Moving averages, spike detection, trend direction |
| Business Impact Agent | Priority scoring: Critical / High / Medium / Low |
| Evidence Retrieval Agent | Hybrid search: vector + BM25 + metadata + time |
| Grounding Agent | Validate every statement, reject unsupported claims |
| Confidence Agent | Estimate confidence from retrieval quality and citations |
| Recommendation Agent | Generate actionable product recommendations |
| Executive Summary Agent | Produce concise management reports |

---

## Tech Stack

### Backend
- **FastAPI** — Async REST API
- **LangGraph** — Agent orchestration
- **Pydantic** — Data validation
- **SQLAlchemy** — ORM with PostgreSQL
- **Sentence Transformers** — Embeddings
- **BERTopic** — Topic modeling
- **Google Gemini** — LLM reasoning

### Storage
- **PostgreSQL** — Normalized analytics schema
- **ChromaDB** — Vector store
- **Redis** — Query cache, dashboard cache, session memory

### Frontend
- **Next.js 15** — React framework
- **TypeScript** — Type safety
- **Tailwind CSS** — Styling
- **shadcn/ui** — Component library
- **Recharts** — Data visualization

### Infrastructure
- **Docker + Docker Compose** — Container orchestration

---

## Pages

| Page | Description |
|---|---|
| Dashboard | KPI overview, health scores, recent issues |
| Product Overview | Per-product health, sentiment breakdown |
| Theme Analytics | Theme distribution, confidence, volume |
| Trend Analytics | Trend charts, spike detection, velocity |
| Evidence Explorer | Browse and filter supporting reviews |
| Executive Summary | AI-generated management report |
| Ask AI | Grounded Q&A with evidence panel |
| System Health | Agent logs, latency, token usage, grounding rate |

---

## Setup

See [SETUP.md](./docs/SETUP.md)

## Deployment

See [DEPLOYMENT.md](./docs/DEPLOYMENT.md)

## API Documentation

See [API.md](./docs/API.md) or visit `/docs` on the running backend.

---

## Core Principles

1. **Evidence before generation** — Never answer without retrieval
2. **Ground every answer** — Every claim references reviews
3. **Refuse when insufficient** — "I don't have sufficient evidence."
4. **Single responsibility** — Every module has one job
5. **Independently replaceable** — Every service is swappable
6. **Observable** — Everything is logged and monitored
7. **Production-first** — No placeholder code

---

## License

Proprietary — Havells India Limited

# Setup Guide — Havells Insight OS

## Prerequisites

| Tool | Minimum Version |
|---|---|
| Docker Desktop | 24.x |
| Docker Compose | 2.x |
| Git | 2.x |

No local Python or Node.js installation is required — everything runs inside Docker.

---

## Step 1 — Clone and configure

```bash
git clone <repo-url> havells
cd havells
cp .env.example .env
```

Open `.env` and set:

```env
POSTGRES_PASSWORD=choose_a_strong_password
REDIS_PASSWORD=choose_a_strong_password
CHROMA_AUTH_TOKEN=choose_a_strong_token
GEMINI_API_KEY=your_google_gemini_api_key_here
```

Get a Gemini API key at: https://aistudio.google.com/app/apikey

---

## Step 2 — Build and start

```bash
docker compose up --build
```

First build downloads ML models (~1.5 GB). Subsequent starts are fast.

Wait for all health checks to pass:

```
havells_postgres  ... healthy
havells_redis     ... healthy
havells_chromadb  ... healthy
havells_backend   ... healthy
```

---

## Step 3 — Seed a product

Before uploading reviews you need at least one Product record.
Use the interactive API docs:

1. Open http://localhost:8000/docs
2. Go to `POST /api/v1/products` (or insert directly via psql)

```bash
docker exec -it havells_postgres psql -U havells -d havells_insight -c "
INSERT INTO products (id, name, category, sub_category)
VALUES (
  '00000000-0000-0000-0000-000000000001',
  'Havells Stealth Air 1200mm Fan',
  'Fans',
  'Ceiling Fans'
);
"
```

---

## Step 4 — Upload reviews

**Option A — JSON API**

```bash
curl -X POST http://localhost:8000/api/v1/reviews/upload \
  -H "Content-Type: application/json" \
  -d '{
    "product_id": "00000000-0000-0000-0000-000000000001",
    "reviews": [
      {
        "product_id": "00000000-0000-0000-0000-000000000001",
        "text": "The fan motor is making a loud grinding noise after 2 months. Very disappointed.",
        "rating": 2,
        "source": "amazon",
        "location": "Mumbai"
      }
    ]
  }'
```

**Option B — CSV Upload**

```bash
curl -X POST http://localhost:8000/api/v1/reviews/upload/csv \
  -F "product_id=00000000-0000-0000-0000-000000000001" \
  -F "file=@sample_reviews.csv"
```

CSV format:
```csv
text,rating,date,source,location
"Fan is very noisy after 1 month",2,2024-05-01,amazon,Delhi
"Great product, runs silently",5,2024-05-02,flipkart,Mumbai
```

---

## Step 5 — Access the dashboard

| Service | URL |
|---|---|
| Frontend Dashboard | http://localhost:3000 |
| Backend API Docs | http://localhost:8000/docs |
| System Health | http://localhost:8000/health/detailed |
| Prometheus Metrics | http://localhost:8000/metrics |

---

## Development mode (without Docker)

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# or: source .venv/bin/activate  # Linux/Mac
pip install -r requirements.txt -r requirements-dev.txt

# Start local PostgreSQL, Redis, ChromaDB first (e.g. via docker compose up postgres redis chromadb)
# then:
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Run tests

```bash
cd backend
pytest
```

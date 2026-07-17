# Havells Insight OS — Local Development Setup (Windows)

## Prerequisites

- Python 3.11+ ✅
- Node.js 20+ ✅
- PostgreSQL (local or remote)
- Redis (local or remote)

## Step 1: Install Backend Dependencies

```powershell
cd d:\havells\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

**Expected time**: 5-10 minutes (depending on ML package compilation)

## Step 2: Set Up PostgreSQL

### Option A: Use Local PostgreSQL

```powershell
# If PostgreSQL is installed locally, create database
psql -U postgres -c "CREATE DATABASE havells_insight;"
psql -U postgres -c "CREATE USER havells WITH PASSWORD 'havells_secret_2024';"
psql -U postgres -c "ALTER ROLE havells WITH CREATEDB;"
psql -U postgres -d havells_insight -f d:\havells\backend\migrations\init.sql
```

### Option B: Use PostgreSQL Docker Container Only

```powershell
docker run -d `
  --name havells_postgres `
  -e POSTGRES_USER=havells `
  -e POSTGRES_PASSWORD=havells_secret_2024 `
  -e POSTGRES_DB=havells_insight `
  -p 5432:5432 `
  postgres:16-alpine
```

## Step 3: Set Up Redis

### Option A: Use Local Redis

```powershell
# If Redis is installed, start it
redis-server
```

### Option B: Use Redis Docker Container Only

```powershell
docker run -d `
  --name havells_redis `
  -e REDIS_PASSWORD=redis_secret_2024 `
  -p 6379:6379 `
  redis:7.2-alpine redis-server --requirepass redis_secret_2024
```

## Step 4: Set Up ChromaDB

### Use ChromaDB Docker Container Only

```powershell
docker run -d `
  --name havells_chromadb `
  -e CHROMA_SERVER_AUTHN_PROVIDER=chromadb.auth.token_authn.TokenAuthenticationServerProvider `
  -e CHROMA_SERVER_AUTHN_CREDENTIALS=chroma_secret_2024 `
  -e IS_PERSISTENT=TRUE `
  -p 8001:8000 `
  chromadb/chroma:latest
```

## Step 5: Configure Environment

Update `d:\havells\.env`:

```dotenv
# Database
DATABASE_URL=postgresql+asyncpg://havells:havells_secret_2024@localhost:5432/havells_insight

# Redis
REDIS_URL=redis://:redis_secret_2024@localhost:6379/0

# ChromaDB
CHROMA_HOST=localhost
CHROMA_PORT=8001
CHROMA_AUTH_TOKEN=chroma_secret_2024

# Gemini API
GEMINI_API_KEY=your_api_key_here

# App settings
ENVIRONMENT=development
LOG_LEVEL=DEBUG
CORS_ORIGINS=http://localhost:3000
```

## Step 6: Run Database Migrations

```powershell
cd d:\havells\backend
.\venv\Scripts\Activate.ps1
alembic upgrade head
```

## Step 7: Start Backend

```powershell
cd d:\havells\backend
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Backend will be available at: **http://localhost:8000**
API docs at: **http://localhost:8000/docs**

## Step 8: Install Frontend Dependencies

```powershell
cd d:\havells\frontend
npm install
```

## Step 9: Start Frontend

```powershell
cd d:\havells\frontend
npm run dev
```

Frontend will be available at: **http://localhost:3000**

---

## Full Quick Start (All Containers Except Backend/Frontend)

```powershell
# 1. Start databases
docker run -d `
  --name havells_postgres `
  -e POSTGRES_USER=havells `
  -e POSTGRES_PASSWORD=havells_secret_2024 `
  -e POSTGRES_DB=havells_insight `
  -p 5432:5432 `
  postgres:16-alpine

docker run -d `
  --name havells_redis `
  -p 6379:6379 `
  redis:7.2-alpine redis-server --requirepass redis_secret_2024

docker run -d `
  --name havells_chromadb `
  -e CHROMA_SERVER_AUTHN_PROVIDER=chromadb.auth.token_authn.TokenAuthenticationServerProvider `
  -e CHROMA_SERVER_AUTHN_CREDENTIALS=chroma_secret_2024 `
  -e IS_PERSISTENT=TRUE `
  -p 8001:8000 `
  chromadb/chroma:latest

# 2. Setup backend
cd d:\havells\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
alembic upgrade head

# 3. Start backend (in new terminal)
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 4. Setup frontend (in another new terminal)
cd d:\havells\frontend
npm install
npm run dev

# Access at http://localhost:3000
```

---

## Verification

### Backend Health Check
```powershell
curl http://localhost:8000/health
```

### API Documentation
```
http://localhost:8000/docs
```

### Dashboard
```
http://localhost:3000
```

---

## Troubleshooting

### Python Dependencies Won't Install
- Make sure you're using Python 3.11+
- Try: `pip install --upgrade pip setuptools wheel`
- Some packages may need build tools (check error message)

### Port Already in Use
- Backend (8000): Change to `--port 8001`
- Frontend (3000): Change to `PORT=3001 npm run dev`
- PostgreSQL (5432): Change port mapping `-p 5433:5432`

### ChromaDB Connection Issues
- Check ChromaDB is running: `docker ps | grep chromadb`
- Verify CHROMA_HOST and CHROMA_PORT in .env
- Check auth token matches CHROMA_AUTH_TOKEN

### Database Connection Issues
- Test: `psql -U havells -h localhost -d havells_insight`
- Verify DATABASE_URL in .env
- Check PostgreSQL is running

---

## Development Tips

- **Hot reload**: Backend uses `--reload` flag (restarts on code changes)
- **Frontend hot reload**: Next.js automatically reloads on save
- **Logs**: Check terminal output for errors
- **Database**: Tables auto-create on first backend start
- **Reset DB**: Delete PostgreSQL data volume and restart


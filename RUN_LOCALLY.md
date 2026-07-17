# Run Havells Locally (No Docker)

## Quick Start

### 1. Backend (New Terminal)
```powershell
cd d:\havells\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Start
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (New Terminal)
```powershell
cd d:\havells\frontend
npm install
npm run dev
```

### 3. Databases (Docker Containers Only)
```powershell
docker run -d --name pg -e POSTGRES_USER=havells -e POSTGRES_PASSWORD=havells_secret_2024 -e POSTGRES_DB=havells_insight -p 5432:5432 postgres:16-alpine

docker run -d --name redis -p 6379:6379 redis:7.2-alpine redis-server --requirepass redis_secret_2024

docker run -d --name chroma -e CHROMA_SERVER_AUTHN_PROVIDER=chromadb.auth.token_authn.TokenAuthenticationServerProvider -e CHROMA_SERVER_AUTHN_CREDENTIALS=chroma_secret_2024 -p 8001:8000 chromadb/chroma:latest
```

## Access
- Dashboard: http://localhost:3000
- API: http://localhost:8000/docs

## .env File
Update with your Gemini API key.

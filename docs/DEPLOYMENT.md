# Deployment Guide — Havells Insight OS

## Production Checklist

Before deploying to production, complete every item:

- [ ] `.env` values are strong, unique secrets (not the defaults)
- [ ] `ENVIRONMENT=production` is set
- [ ] `GEMINI_API_KEY` is a valid, scoped API key
- [ ] CORS origins are restricted to your actual domain
- [ ] SSL/TLS termination is configured (via load balancer or certbot)
- [ ] PostgreSQL is backed up on a schedule
- [ ] Log aggregation is connected (Datadog, CloudWatch, ELK)
- [ ] Prometheus + Grafana dashboards are set up
- [ ] Rate limiting is tuned for expected load

---

## Docker Compose (single server)

Suitable for staging or low-traffic production.

```bash
# Pull latest
git pull origin main

# Rebuild and restart with zero downtime
docker compose pull
docker compose up -d --build --remove-orphans

# Verify
docker compose ps
curl http://localhost/health
```

---

## Environment Variables Reference

| Variable | Required | Description |
|---|---|---|
| `POSTGRES_USER` | Yes | PostgreSQL username |
| `POSTGRES_PASSWORD` | Yes | PostgreSQL password (strong) |
| `POSTGRES_DB` | Yes | Database name |
| `REDIS_PASSWORD` | Yes | Redis auth password |
| `CHROMA_AUTH_TOKEN` | Yes | ChromaDB bearer token |
| `GEMINI_API_KEY` | Yes | Google Gemini API key |
| `ENVIRONMENT` | Yes | `production` / `staging` / `development` |
| `LOG_LEVEL` | No | `INFO` (default) |
| `CORS_ORIGINS` | Yes | Comma-separated allowed origins |
| `NEXT_PUBLIC_API_URL` | Yes | Backend URL visible to browser |

---

## Scaling Considerations

### Backend workers

The Dockerfile starts with 2 Uvicorn workers. For higher traffic:

```yaml
# docker-compose.yml backend service command:
command: ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

Rule: workers = (2 × CPU cores) + 1

### ML model loading

Sentence Transformers and the sentiment model are downloaded at Docker build time into the image. No cold-start delay in production.

### ChromaDB

For large review volumes (>1M reviews), consider:
- Using ChromaDB in persistent mode with an NFS-backed volume
- Or replacing ChromaDB with Qdrant or Weaviate — the `VectorStore` class is the only integration point

### PostgreSQL

For production, use a managed PostgreSQL (AWS RDS, GCP Cloud SQL) instead of the containerized one:
```env
DATABASE_URL=postgresql+asyncpg://user:password@your-rds-host:5432/havells_insight
```

---

## Monitoring

The backend exposes:
- `/health` — liveness probe for load balancer
- `/health/detailed` — full dependency health
- `/metrics` — Prometheus metrics endpoint

Key metrics to alert on:
- `havells_http_request_duration_seconds` > 5s
- Agent `error_rate` > 5%
- Agent `grounding_rate` < 70%
- PostgreSQL connection pool exhaustion

---

## Database Backup

```bash
# Backup
docker exec havells_postgres pg_dump -U havells havells_insight | gzip > backup_$(date +%F).sql.gz

# Restore
gunzip -c backup_2024-01-01.sql.gz | docker exec -i havells_postgres psql -U havells -d havells_insight
```

---

## Logs

```bash
# All services
docker compose logs -f

# Backend only
docker compose logs -f backend

# Last 100 lines
docker compose logs --tail=100 backend
```

Logs are structured JSON in production. Pipe to your log aggregator directly from Docker's logging driver.

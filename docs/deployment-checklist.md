# VoltRoute AI — Production Deployment Checklist

> **Note:** No cloud deployment has been performed automatically. Complete these steps with your own credentials in Vercel, Render, and your managed PostgreSQL/PostGIS & Redis providers.

## 1. Required Services

- **PostgreSQL 16 + PostGIS** (e.g., Neon, Supabase, Render Postgres with PostGIS enabled, or RDS)
- **Redis 7** (e.g., Upstash Redis or Render Key Value)
- **Backend API & Worker:** Render (`render.yaml`)
- **Frontend:** Vercel (`frontend/vercel.json`)

## 2. Environment Variables to Configure (Never Commit `.env`)

### Backend (`backend/.env` locally / Render dashboard in prod)
- `APP_ENV=production`
- `DATABASE_URL` (`postgresql+psycopg://USER:PASS@HOST:5432/DBNAME`)
- `REDIS_URL` (`rediss://...` or `redis://...`)
- `JWT_SECRET_KEY` (generate via `python -c "import secrets; print(secrets.token_urlsafe(48))"`)
- `JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60`
- `CORS_ORIGINS` (exact Vercel production URL, comma-separated)
- `OSRM_BASE_URL` (self-hosted recommended for production SLA)
- `OSRM_TIMEOUT_SECONDS=10`
- `RATE_LIMIT_PER_MINUTE=120`

### Frontend (`frontend/.env` locally / Vercel dashboard in prod)
- `VITE_API_BASE_URL=https://<your-render-api>.onrender.com/api/v1`
- `VITE_APP_NAME=VoltRoute AI`

## 3. Migrations & Seed Commands

```bash
# Apply all Alembic migrations (0001 through 0004)
cd backend
alembic upgrade head

# Optionally load sample data
cd ..
python data/seed.py
```

## 4. Verification Smoke Checks

1. `GET https://<api>/health` → returns `{ "status": "ok" }`
2. `GET https://<api>/api/v1/health?deep=true` → confirms `database: ok` and `redis: ok`
3. Verify `X-Content-Type-Options: nosniff` and `X-Frame-Options: DENY` headers
4. Register an Admin user via `POST /api/v1/auth/register` and login via `POST /api/v1/auth/login`
5. Load frontend Vercel URL and confirm `/dashboard`, `/fleet`, `/deliveries`, `/allocation`, `/route-optimizer`, `/battery-intelligence`, `/charging-stations`, `/charging-scheduler`, `/simulation`, and `/analytics` render without CORS errors

## 5. Known Limitations & Troubleshooting

- **In-memory rate limiter:** single-process sliding window; use Redis-backed rate limiting when scaling to multiple API replicas.
- **Public OSRM rate limits:** public `router.project-osrm.org` is rate-limited; host your own OSRM container for production.
- **PostGIS extension required:** ensure `CREATE EXTENSION IF NOT EXISTS postgis;` is permitted on your managed PostgreSQL instance before running `alembic upgrade head`.

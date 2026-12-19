# VoltRoute AI

Intelligent EV Fleet, Route and Charging Optimization Platform — **Section 1: Full-Stack Foundation**.

## Tech Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, shadcn/ui conventions, React Router, Lucide Icons, Vitest
- **Backend:** FastAPI, Python 3.11+, Pydantic v2, SQLAlchemy 2, Alembic, GeoAlchemy2, Redis
- **Data & Infra:** PostgreSQL 16 with PostGIS 3.4, Redis 7, Docker Compose

## Monorepo Structure

```text
E_Vehical/
├── frontend/          # Enterprise dark navy React 19 dashboard
├── backend/           # FastAPI v1 API, SQLAlchemy 2 models, Alembic migrations
├── data/              # Separate seed_data.json & idempotent seed.py
├── docs/              # Architecture documentation
├── scripts/           # Setup scripts (setup.ps1, setup.sh)
├── docker-compose.yml # PostGIS + Redis services
└── .env.example       # Docker Compose env template
```

## Quick Start

### 1. Run installation script

Windows PowerShell:
```powershell
.\scripts\setup.ps1
```

Linux/macOS:
```bash
chmod +x scripts/setup.sh
./scripts/setup.sh
```

### 2. Configure local environment variables (never commit `.env`)

- Copy `.env.example` → `.env` and set `POSTGRES_PASSWORD`.
- Copy `backend/.env.example` → `backend/.env` and set:
  - `DATABASE_URL`
  - `REDIS_URL`
  - `JWT_SECRET_KEY` (generate locally: `python -c "import secrets; print(secrets.token_urlsafe(48))"`)
  - `CORS_ORIGINS`
- Copy `frontend/.env.example` → `frontend/.env` and verify `VITE_API_BASE_URL`.

### 3. Start PostgreSQL (PostGIS) and Redis

```bash
docker compose up -d
```

### 4. Run database migrations & seed data

```bash
cd backend
# Windows: .\.venv\Scripts\alembic.exe upgrade head
# POSIX:   .venv/bin/alembic upgrade head
alembic upgrade head
cd ..
python data/seed.py
```

### 5. Run apps locally

Backend:
```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

Frontend:
```bash
cd frontend
npm run dev
```

## Available Routes

- `/dashboard`
- `/fleet`
- `/deliveries`
- `/allocation`
- `/route-optimizer`
- `/battery-intelligence`
- `/charging-stations`
- `/charging-scheduler`
- `/simulation`
- `/analytics`
- `/settings`

## Linting & Tests

Backend (from `backend/`):
```bash
ruff check .
pytest
```

Frontend (from `frontend/`):
```bash
npm run lint
npm run build
npm test
```

## Scope Note

Section 1 provides the full-stack architecture, database schema, infrastructure, and UI shell. Optimization engines are intentionally not implemented in this section.

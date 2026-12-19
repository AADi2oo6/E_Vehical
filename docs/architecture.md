# VoltRoute AI — Section 1 Architecture

## Overview

Section 1 establishes the modular full-stack foundation for **VoltRoute AI**, an intelligent EV fleet, route, and charging optimization platform. Optimization engines (allocation, routing, charging scheduling, and simulation) are intentionally deferred beyond this section.

## Monorepo Layout

| Directory | Purpose |
| --- | --- |
| `frontend/` | React 19, TypeScript, Vite, Tailwind CSS v4, shadcn/ui-style primitives, React Router |
| `backend/` | FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, GeoAlchemy2 (PostGIS), Redis client |
| `data/` | Standalone sample dataset (`seed_data.json`) and idempotent seeder (`seed.py`) |
| `docs/` | Architecture notes and technical documentation |
| `scripts/` | Cross-platform local installation scripts (`setup.ps1`, `setup.sh`) |

## Database Schema (Alembic `0001_initial_schema`)

- `users`: Platform operator accounts with role-based enum (`admin`, `dispatcher`, `analyst`, `viewer`).
- `battery_specs`: Pack chemistry, usable/total capacity, AC/DC charge rates, efficiency, and cycle life.
- `vehicles`: EV records with FK to `battery_specs`, SoC/SoH tracking, and PostGIS `POINT(4326)` `last_location`.
- `deliveries`: Jobs with weight/volume, time windows, priority, FK to `vehicles`, and PostGIS `pickup_location`/`dropoff_location`.
- `charging_stations`: Depot/public chargers with connector metadata, port counts, power, pricing, and PostGIS `location`.
- `optimization_runs`: Audit table for future solvers with JSON parameters/results and FK to `users`.

All tables include UTC `created_at` and `updated_at` timestamps and targeted indexes.

## Error & Health Conventions

- API prefix: `/api/v1`
- Health endpoints: `GET /health` and `GET /api/v1/health` (pass `?deep=true` to actively ping PostgreSQL and Redis)
- Unified error envelope: `{ "error": { "code", "message", "request_id", "details" } }`

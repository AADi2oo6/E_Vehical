#!/usr/bin/env bash
set -euo pipefail

echo "==> Setting up VoltRoute AI"

if [ ! -d "backend/.venv" ]; then
  python3 -m venv backend/.venv
fi
backend/.venv/bin/python -m pip install --upgrade pip
backend/.venv/bin/pip install -r backend/requirements-dev.txt

(cd frontend && npm install)

echo "==> Setup complete."
echo "Next steps:"
echo "  1. Copy .env.example -> .env and set POSTGRES_PASSWORD"
echo "  2. Copy backend/.env.example -> backend/.env and set DATABASE_URL, REDIS_URL, JWT_SECRET_KEY"
echo "  3. Copy frontend/.env.example -> frontend/.env"
echo "  4. Start PostGIS & Redis: docker compose up -d"
echo "  5. Apply migrations: cd backend && .venv/bin/alembic upgrade head"

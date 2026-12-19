$ErrorActionPreference = "Stop"

Write-Host "==> Setting up VoltRoute AI (Windows PowerShell)"

# Backend virtual environment
if (-not (Test-Path "backend\.venv")) {
    python -m venv backend\.venv
}
& "backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "backend\.venv\Scripts\pip.exe" install -r backend\requirements-dev.txt

# Frontend dependencies
Push-Location frontend
npm install
Pop-Location

Write-Host "==> Setup complete."
Write-Host "Next steps:"
Write-Host "  1. Copy .env.example -> .env and set POSTGRES_PASSWORD"
Write-Host "  2. Copy backend\.env.example -> backend\.env and set DATABASE_URL, REDIS_URL, JWT_SECRET_KEY"
Write-Host "  3. Copy frontend\.env.example -> frontend\.env"
Write-Host "  4. Start PostGIS & Redis: docker compose up -d"
Write-Host "  5. Apply migrations: cd backend; .\.venv\Scripts\alembic.exe upgrade head"

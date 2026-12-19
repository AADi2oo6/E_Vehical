# VoltRoute AI — API Overview (`/api/v1`)

## Health

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Root health endpoint |
| `GET` | `/api/v1/health` | API v1 health endpoint (`?deep=true` pings PostgreSQL and Redis) |

## Dashboard (Section 2: Fleet Command Center)

All dashboard endpoints read actual persisted SQLAlchemy records from PostgreSQL (no invented live GPS telemetry or fabricated savings).

| Method | Endpoint | Query Params | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/dashboard/summary` | `date_from`, `date_to`, `depot`, `status` | 8 KPI metrics, `has_data` flag, and available depot list |
| `GET` | `/api/v1/dashboard/energy-trends` | `date_from`, `date_to`, `depot` | Daily estimated energy demand (kWh) derived from persisted deliveries (`is_estimated: true`) |
| `GET` | `/api/v1/dashboard/battery-distribution` | `depot`, `status` | Vehicle counts across 5 SoC buckets plus average SoC (%) |
| `GET` | `/api/v1/dashboard/delivery-status` | `date_from`, `date_to`, `depot` | Counts grouped by delivery status |
| `GET` | `/api/v1/dashboard/activity` | `depot`, `status`, `limit`, `offset` | Paginated vehicle activity table rows |
| `GET` | `/api/v1/dashboard/alerts` | `depot`, `limit` | Operational alerts derived from low battery (`<= 25%` warning, `<= 15%` critical), maintenance status, and degraded/offline chargers |
| `POST` | `/api/v1/dashboard/seed-demo` | — | Idempotent demo seeder for empty databases; all created records are explicitly prefixed/labeled `DEMO` |

## Error Envelope

All errors (including 404 and validation errors) return:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human readable message",
    "request_id": "uuid",
    "details": []
  }
}
```

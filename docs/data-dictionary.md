# VoltRoute AI — Data Dictionary

## Coordinate System & Timestamps

- **Spatial reference system:** All coordinates use **WGS 84 (`EPSG:4326`)**.
  - `latitude`: decimal degrees in `[-90, 90]`
  - `longitude`: decimal degrees in `[-180, 180]`
  - Stored in PostgreSQL/PostGIS as `geometry(POINT, 4326)` (`SRID=4326;POINT(lon lat)`).
- **Timestamps:** All delivery time windows and audit timestamps must be **timezone-aware ISO 8601** (e.g., `2026-12-21T08:00:00Z` or `+05:30`) and are normalized to **UTC** on persistence.

---

## Vehicles (`vehicles` + `battery_specs`)

Sample file: [`data/sample_vehicles.csv`](../data/sample_vehicles.csv)

| Field | Type | Required | Constraints | Description |
| --- | --- | --- | --- | --- |
| `id` | UUID | Auto | Primary key | Unique vehicle identifier |
| `registration` | string | Yes | Unique, 2–40 chars | License/registration identifier (normalized uppercase) |
| `fleet_code` | string | Optional | Unique, defaults to `registration` | Internal fleet code |
| `make` | string | Optional | Defaults to `Generic EV` | Vehicle manufacturer |
| `model` | string | Yes | 1–80 chars | Vehicle model name |
| `model_year` | integer | Optional | `2010–2035` | Model year |
| `battery_capacity_kwh` | float | Yes | `> 0`, `<= 2000` | Gross battery pack capacity in kWh |
| `soc_pct` | float | Yes | `0–100` | Current State of Charge (%) |
| `soh_pct` | float | Yes | `0–100` | Battery State of Health (%) |
| `payload_capacity_kg` | float | Yes | `>= 0` | Maximum cargo payload in kg |
| `consumption_kwh_per_km` | float | Yes | `> 0`, `<= 10` | Energy consumption rate (kWh/km) |
| `connector_type` | string | Yes | e.g. `CCS2`, `Type 2`, `NACS`, `CHAdeMO` | Supported charging connector |
| `latitude` / `longitude` | float | Optional | WGS84 bounds | Current known location |
| `depot_name` | string | Optional | Max 120 chars | Home depot name |
| `status` | enum | Yes | `available`, `en_route`, `charging`, `maintenance`, `offline` | Current operational status |
| `created_at` / `updated_at` | datetime | Auto | UTC timezone-aware | Audit timestamps |

---

## Deliveries (`deliveries`)

Sample file: [`data/sample_deliveries.csv`](../data/sample_deliveries.csv)

| Field | Type | Required | Constraints | Description |
| --- | --- | --- | --- | --- |
| `id` | UUID | Auto | Primary key | Unique delivery identifier |
| `reference_code` | string | Yes | Unique, 1–48 chars | External/dispatch reference |
| `customer_name` | string | Yes | 1–160 chars | Recipient or customer name |
| `pickup_latitude` / `pickup_longitude` | float | Yes | WGS84 bounds | Pickup coordinate |
| `dropoff_latitude` / `dropoff_longitude` | float | Yes | WGS84 bounds | Dropoff coordinate |
| `pickup_address` / `dropoff_address` | string | Optional | Max 255 chars | Street/depot description |
| `package_weight_kg` | float | Yes | `>= 0` | Cargo weight in kg |
| `volume_m3` | float | Optional | `>= 0` | Cargo volume in cubic meters |
| `service_time_minutes` | integer | Yes | `0–480` | Estimated unloading/service duration in minutes |
| `earliest_delivery` | datetime | Yes | Timezone-aware ISO 8601 | Start of allowed delivery window |
| `latest_delivery` | datetime | Yes | Timezone-aware, `> earliest_delivery` | End of allowed delivery window |
| `priority` | enum | Yes | `low`, `normal`, `high`, `critical` | Dispatch priority |
| `status` | enum | Yes | `pending`, `assigned`, `in_transit`, `delivered`, `cancelled` | Delivery lifecycle status |
| `assigned_vehicle_id` | UUID | Optional | FK → `vehicles.id` | Assigned EV if scheduled |
| `created_at` / `updated_at` | datetime | Auto | UTC timezone-aware | Audit timestamps |

---

## Destructive Operation Rules

- Deleting a **vehicle** with any `assigned` or `in_transit` deliveries is rejected with `409 Conflict` (`ACTIVE_ASSIGNMENT_CONFLICT`).
- Deleting a **delivery** in `assigned` or `in_transit` status is rejected with `409 Conflict` (`ACTIVE_ASSIGNMENT_CONFLICT`).

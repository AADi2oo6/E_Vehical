# Battery Energy & Range Model Documentation

## 1. Deterministic Baseline Model (`baseline-v1.0`)

Always active when no trained ML artifact exists or when labeled telemetry count is below `30`:

- **SoH-adjusted usable energy:** `usable_capacity_kwh * (effective_soh_pct / 100)`
  - Uses `measured_soh_pct` from `battery_telemetry` **only when directly measured**.
  - Never labels profile/estimated SoH as measured SoH.
- **Load factor:** `1 + 0.15 * min(payload_kg / payload_capacity_kg, 1)`
- **Temperature derating:** cold penalty below `10°C` (up to `+30%`), heat penalty above `30°C` (up to `+16%`).
- **Predicted energy (kWh):** `distance_km * efficiency_kwh_per_km * load_factor * temp_factor`.

## 2. Optional Supervised ML Model (`xgboost-v1-*`)

- **Minimum dataset:** `30` labeled telemetry records with non-null `energy_consumed_kwh` and `distance_km > 0`.
- **Features:** `distance_km`, `payload_kg`, `temperature_c`, `avg_speed_kmh`, `soc_pct`.
- **Validation split:** Strict **chronological** 70% train / 15% validation / 15% test ordered by `recorded_at`.
- **Metrics reported:** `MAE` and `RMSE` (kWh) on validation and test splits.
- **Artifacts:** Saved safely to `backend/artifacts/battery_energy_model.joblib` (git-ignored) and `backend/artifacts/battery_energy_model.meta.json`.

## 3. Retraining Workflow

1. Ingest labeled trip telemetry via `POST /api/v1/battery/telemetry`.
2. Trigger `POST /api/v1/battery/train` (or click **Train ML Model** in `/battery-intelligence`).
3. Verify `validation_mae_kwh`, `test_mae_kwh`, and `test_rmse_kwh` before relying on ML forecasts.

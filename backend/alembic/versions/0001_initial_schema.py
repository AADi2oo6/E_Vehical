"""Initial VoltRoute AI schema with PostGIS geometry support.

Revision ID: 0001_initial_schema
Revises: None
Create Date: 2026-12-19 23:45:00
"""

from collections.abc import Sequence

import geoalchemy2
import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "admin", "dispatcher", "analyst", "viewer", name="user_role", native_enum=False
            ),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)
    op.create_index("ix_users_role_active", "users", ["role", "is_active"], unique=False)

    op.create_table(
        "battery_specs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("chemistry", sa.String(length=60), nullable=False),
        sa.Column("capacity_kwh", sa.Float(), nullable=False),
        sa.Column("usable_capacity_kwh", sa.Float(), nullable=False),
        sa.Column("max_dc_charge_kw", sa.Float(), nullable=False),
        sa.Column("max_ac_charge_kw", sa.Float(), nullable=False),
        sa.Column("nominal_voltage_v", sa.Float(), nullable=False),
        sa.Column("efficiency_kwh_per_km", sa.Float(), nullable=False),
        sa.Column("cycle_life_rating", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_battery_specs")),
    )
    op.create_index(op.f("ix_battery_specs_name"), "battery_specs", ["name"], unique=True)
    op.create_index(
        "ix_battery_specs_chemistry_capacity",
        "battery_specs",
        ["chemistry", "capacity_kwh"],
        unique=False,
    )

    op.create_table(
        "charging_stations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("station_code", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("operator", sa.String(length=120), nullable=False),
        sa.Column("address", sa.String(length=255), nullable=False),
        sa.Column(
            "location",
            geoalchemy2.types.Geometry(geometry_type="POINT", srid=4326),
            nullable=False,
        ),
        sa.Column("connector_types", sa.String(length=160), nullable=False),
        sa.Column("total_ports", sa.Integer(), nullable=False),
        sa.Column("available_ports", sa.Integer(), nullable=False),
        sa.Column("max_power_kw", sa.Float(), nullable=False),
        sa.Column("cost_per_kwh", sa.Float(), nullable=False),
        sa.Column("is_depot_private", sa.Boolean(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "operational",
                "degraded",
                "offline",
                "maintenance",
                name="station_status",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_charging_stations")),
    )
    op.create_index(
        op.f("ix_charging_stations_station_code"),
        "charging_stations",
        ["station_code"],
        unique=True,
    )
    op.create_index(
        "ix_charging_stations_status_power",
        "charging_stations",
        ["status", "max_power_kw"],
        unique=False,
    )

    op.create_table(
        "vehicles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("fleet_code", sa.String(length=40), nullable=False),
        sa.Column("vin", sa.String(length=32), nullable=False),
        sa.Column("make", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("model_year", sa.Integer(), nullable=False),
        sa.Column("payload_capacity_kg", sa.Float(), nullable=False),
        sa.Column("cargo_volume_m3", sa.Float(), nullable=False),
        sa.Column("current_soc_pct", sa.Float(), nullable=False),
        sa.Column("soh_pct", sa.Float(), nullable=False),
        sa.Column("odometer_km", sa.Float(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "available",
                "en_route",
                "charging",
                "maintenance",
                "offline",
                name="vehicle_status",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("depot_name", sa.String(length=120), nullable=True),
        sa.Column(
            "last_location",
            geoalchemy2.types.Geometry(geometry_type="POINT", srid=4326),
            nullable=True,
        ),
        sa.Column("battery_spec_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["battery_spec_id"],
            ["battery_specs.id"],
            name=op.f("fk_vehicles_battery_spec_id_battery_specs"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vehicles")),
        sa.UniqueConstraint("vin", name=op.f("uq_vehicles_vin")),
    )
    op.create_index(op.f("ix_vehicles_fleet_code"), "vehicles", ["fleet_code"], unique=True)
    op.create_index(
        "ix_vehicles_status_soc", "vehicles", ["status", "current_soc_pct"], unique=False
    )
    op.create_index("ix_vehicles_battery_spec_id", "vehicles", ["battery_spec_id"], unique=False)

    op.create_table(
        "deliveries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reference_code", sa.String(length=48), nullable=False),
        sa.Column("customer_name", sa.String(length=160), nullable=False),
        sa.Column("pickup_address", sa.String(length=255), nullable=False),
        sa.Column("dropoff_address", sa.String(length=255), nullable=False),
        sa.Column(
            "pickup_location",
            geoalchemy2.types.Geometry(geometry_type="POINT", srid=4326),
            nullable=True,
        ),
        sa.Column(
            "dropoff_location",
            geoalchemy2.types.Geometry(geometry_type="POINT", srid=4326),
            nullable=True,
        ),
        sa.Column("weight_kg", sa.Float(), nullable=False),
        sa.Column("volume_m3", sa.Float(), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "priority",
            sa.Enum(
                "low",
                "normal",
                "high",
                "critical",
                name="delivery_priority",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "assigned",
                "in_transit",
                "delivered",
                "cancelled",
                name="delivery_status",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("assigned_vehicle_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["assigned_vehicle_id"],
            ["vehicles.id"],
            name=op.f("fk_deliveries_assigned_vehicle_id_vehicles"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_deliveries")),
    )
    op.create_index(
        op.f("ix_deliveries_reference_code"),
        "deliveries",
        ["reference_code"],
        unique=True,
    )
    op.create_index(
        "ix_deliveries_status_priority",
        "deliveries",
        ["status", "priority"],
        unique=False,
    )
    op.create_index(
        "ix_deliveries_window",
        "deliveries",
        ["window_start", "window_end"],
        unique=False,
    )
    op.create_index(
        "ix_deliveries_assigned_vehicle_id",
        "deliveries",
        ["assigned_vehicle_id"],
        unique=False,
    )

    op.create_table(
        "optimization_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_code", sa.String(length=48), nullable=False),
        sa.Column(
            "run_type",
            sa.Enum(
                "allocation",
                "routing",
                "charging_schedule",
                "combined",
                name="optimization_type",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "queued",
                "running",
                "completed",
                "failed",
                "cancelled",
                name="optimization_status",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("solver_name", sa.String(length=80), nullable=True),
        sa.Column("input_parameters", sa.JSON(), nullable=False),
        sa.Column("result_summary", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("objective_value", sa.Float(), nullable=True),
        sa.Column("runtime_ms", sa.Float(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requested_by_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_id"],
            ["users.id"],
            name=op.f("fk_optimization_runs_requested_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_optimization_runs")),
    )
    op.create_index(
        op.f("ix_optimization_runs_run_code"),
        "optimization_runs",
        ["run_code"],
        unique=True,
    )
    op.create_index(
        "ix_optimization_runs_status_type",
        "optimization_runs",
        ["status", "run_type"],
        unique=False,
    )
    op.create_index(
        "ix_optimization_runs_requested_by_id",
        "optimization_runs",
        ["requested_by_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_optimization_runs_requested_by_id", table_name="optimization_runs")
    op.drop_index("ix_optimization_runs_status_type", table_name="optimization_runs")
    op.drop_index(op.f("ix_optimization_runs_run_code"), table_name="optimization_runs")
    op.drop_table("optimization_runs")

    op.drop_index("ix_deliveries_assigned_vehicle_id", table_name="deliveries")
    op.drop_index("ix_deliveries_window", table_name="deliveries")
    op.drop_index("ix_deliveries_status_priority", table_name="deliveries")
    op.drop_index(op.f("ix_deliveries_reference_code"), table_name="deliveries")
    op.drop_table("deliveries")

    op.drop_index("ix_vehicles_battery_spec_id", table_name="vehicles")
    op.drop_index("ix_vehicles_status_soc", table_name="vehicles")
    op.drop_index(op.f("ix_vehicles_fleet_code"), table_name="vehicles")
    op.drop_table("vehicles")

    op.drop_index("ix_charging_stations_status_power", table_name="charging_stations")
    op.drop_index(op.f("ix_charging_stations_station_code"), table_name="charging_stations")
    op.drop_table("charging_stations")

    op.drop_index("ix_battery_specs_chemistry_capacity", table_name="battery_specs")
    op.drop_index(op.f("ix_battery_specs_name"), table_name="battery_specs")
    op.drop_table("battery_specs")

    op.drop_index("ix_users_role_active", table_name="users")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")

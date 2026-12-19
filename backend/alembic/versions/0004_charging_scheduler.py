"""Add chargers, charging_reservations, charging_sessions, and station power/hours fields.

Revision ID: 0004_charging_scheduler
Revises: 0003_battery_telemetry
Create Date: 2026-12-20 00:18:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_charging_scheduler"
down_revision: str | None = "0003_battery_telemetry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "charging_stations",
        sa.Column(
            "station_power_capacity_kw",
            sa.Float(),
            server_default="300.0",
            nullable=False,
        ),
    )
    op.add_column(
        "charging_stations",
        sa.Column("peak_tariff_per_kwh", sa.Float(), nullable=True),
    )
    op.add_column(
        "charging_stations",
        sa.Column("opening_hour_utc", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "charging_stations",
        sa.Column("closing_hour_utc", sa.Integer(), server_default="24", nullable=False),
    )

    op.create_table(
        "chargers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("station_id", sa.Uuid(), nullable=False),
        sa.Column("charger_code", sa.String(length=48), nullable=False),
        sa.Column("connector_type", sa.String(length=40), nullable=False),
        sa.Column("max_power_kw", sa.Float(), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False),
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
            ["station_id"],
            ["charging_stations.id"],
            name=op.f("fk_chargers_station_id_charging_stations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chargers")),
    )
    op.create_index(op.f("ix_chargers_charger_code"), "chargers", ["charger_code"], unique=True)
    op.create_index(
        "ix_chargers_station_connector",
        "chargers",
        ["station_id", "connector_type"],
        unique=False,
    )

    op.create_table(
        "charging_reservations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("station_id", sa.Uuid(), nullable=False),
        sa.Column("charger_id", sa.Uuid(), nullable=False),
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("schedule_run_id", sa.Uuid(), nullable=True),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("energy_kwh", sa.Float(), nullable=False),
        sa.Column("estimated_cost", sa.Float(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "scheduled",
                "active",
                "completed",
                "cancelled",
                name="reservation_status",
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
        sa.ForeignKeyConstraint(
            ["charger_id"],
            ["chargers.id"],
            name=op.f("fk_charging_reservations_charger_id_chargers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["schedule_run_id"],
            ["optimization_runs.id"],
            name=op.f("fk_charging_reservations_schedule_run_id_optimization_runs"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["station_id"],
            ["charging_stations.id"],
            name=op.f("fk_charging_reservations_station_id_charging_stations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["vehicle_id"],
            ["vehicles.id"],
            name=op.f("fk_charging_reservations_vehicle_id_vehicles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_charging_reservations")),
    )
    op.create_index(
        "ix_charging_res_charger_window",
        "charging_reservations",
        ["charger_id", "start_time", "end_time"],
        unique=False,
    )
    op.create_index(
        "ix_charging_res_vehicle_status",
        "charging_reservations",
        ["vehicle_id", "status"],
        unique=False,
    )

    op.create_table(
        "charging_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reservation_id", sa.Uuid(), nullable=True),
        sa.Column("charger_id", sa.Uuid(), nullable=False),
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("starting_soc_pct", sa.Float(), nullable=False),
        sa.Column("ending_soc_pct", sa.Float(), nullable=True),
        sa.Column("energy_delivered_kwh", sa.Float(), nullable=False),
        sa.Column("cost", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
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
            ["charger_id"],
            ["chargers.id"],
            name=op.f("fk_charging_sessions_charger_id_chargers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"],
            ["charging_reservations.id"],
            name=op.f("fk_charging_sessions_reservation_id_charging_reservations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["vehicle_id"],
            ["vehicles.id"],
            name=op.f("fk_charging_sessions_vehicle_id_vehicles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_charging_sessions")),
    )
    op.create_index(
        "ix_charging_sessions_vehicle_started",
        "charging_sessions",
        ["vehicle_id", "started_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_charging_sessions_vehicle_started", table_name="charging_sessions")
    op.drop_table("charging_sessions")
    op.drop_index("ix_charging_res_vehicle_status", table_name="charging_reservations")
    op.drop_index("ix_charging_res_charger_window", table_name="charging_reservations")
    op.drop_table("charging_reservations")
    op.drop_index("ix_chargers_station_connector", table_name="chargers")
    op.drop_index(op.f("ix_chargers_charger_code"), table_name="chargers")
    op.drop_table("chargers")
    op.drop_column("charging_stations", "closing_hour_utc")
    op.drop_column("charging_stations", "opening_hour_utc")
    op.drop_column("charging_stations", "peak_tariff_per_kwh")
    op.drop_column("charging_stations", "station_power_capacity_kw")

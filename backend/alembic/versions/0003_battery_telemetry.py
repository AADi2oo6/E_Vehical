"""Add battery_telemetry table for Section 6 Battery Intelligence.

Revision ID: 0003_battery_telemetry
Revises: 0002_fleet_delivery_fields
Create Date: 2026-12-20 00:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_battery_telemetry"
down_revision: str | None = "0002_fleet_delivery_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "battery_telemetry",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("soc_pct", sa.Float(), nullable=False),
        sa.Column("measured_soh_pct", sa.Float(), nullable=True),
        sa.Column("temperature_c", sa.Float(), nullable=True),
        sa.Column("energy_consumed_kwh", sa.Float(), nullable=True),
        sa.Column("distance_km", sa.Float(), nullable=True),
        sa.Column("payload_kg", sa.Float(), nullable=True),
        sa.Column("avg_speed_kmh", sa.Float(), nullable=True),
        sa.Column("charging_cycles", sa.Integer(), nullable=True),
        sa.Column("odometer_km", sa.Float(), nullable=True),
        sa.Column("data_source", sa.String(length=60), nullable=False, server_default="telemetry"),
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
            ["vehicle_id"],
            ["vehicles.id"],
            name=op.f("fk_battery_telemetry_vehicle_id_vehicles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_battery_telemetry")),
    )
    op.create_index(
        "ix_battery_telemetry_vehicle_recorded",
        "battery_telemetry",
        ["vehicle_id", "recorded_at"],
        unique=False,
    )
    op.create_index(
        "ix_battery_telemetry_recorded_at",
        "battery_telemetry",
        ["recorded_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_battery_telemetry_recorded_at", table_name="battery_telemetry")
    op.drop_index("ix_battery_telemetry_vehicle_recorded", table_name="battery_telemetry")
    op.drop_table("battery_telemetry")

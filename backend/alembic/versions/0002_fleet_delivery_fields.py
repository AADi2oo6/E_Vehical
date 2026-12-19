"""Add Section 3 vehicle registration, connector_type, and delivery service_time_minutes.

Revision ID: 0002_fleet_delivery_fields
Revises: 0001_initial_schema
Create Date: 2026-12-20 00:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_fleet_delivery_fields"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("vehicles", sa.Column("registration", sa.String(length=40), nullable=True))
    op.add_column(
        "vehicles",
        sa.Column(
            "connector_type",
            sa.String(length=40),
            server_default="CCS2",
            nullable=False,
        ),
    )
    op.create_index(op.f("ix_vehicles_registration"), "vehicles", ["registration"], unique=True)

    op.add_column(
        "deliveries",
        sa.Column(
            "service_time_minutes",
            sa.Integer(),
            server_default="15",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("deliveries", "service_time_minutes")
    op.drop_index(op.f("ix_vehicles_registration"), table_name="vehicles")
    op.drop_column("vehicles", "connector_type")
    op.drop_column("vehicles", "registration")

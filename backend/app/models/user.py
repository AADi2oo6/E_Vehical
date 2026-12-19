import uuid
from enum import StrEnum

from sqlalchemy import Boolean, Enum, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class UserRole(StrEnum):
    ADMIN = "admin"
    DISPATCHER = "dispatcher"
    ANALYST = "analyst"
    VIEWER = "viewer"


class User(TimestampMixin, Base):
    """Platform operator / user account."""

    __tablename__ = "users"
    __table_args__ = (Index("ix_users_role_active", "role", "is_active"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", native_enum=False),
        default=UserRole.DISPATCHER,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    optimization_runs: Mapped[list["OptimizationRun"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="requested_by",
    )

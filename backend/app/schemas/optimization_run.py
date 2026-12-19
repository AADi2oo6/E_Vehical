import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.optimization_run import OptimizationStatus, OptimizationType


class OptimizationRunCreate(BaseModel):
    run_code: str = Field(..., min_length=1, max_length=48)
    run_type: OptimizationType
    solver_name: str | None = Field(default=None, max_length=80)
    input_parameters: dict[str, Any] = Field(default_factory=dict)
    requested_by_id: uuid.UUID | None = None


class OptimizationRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_code: str
    run_type: OptimizationType
    status: OptimizationStatus
    solver_name: str | None
    input_parameters: dict[str, Any]
    result_summary: dict[str, Any] | None
    error_message: str | None
    objective_value: float | None
    runtime_ms: float | None
    started_at: datetime | None
    completed_at: datetime | None
    requested_by_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

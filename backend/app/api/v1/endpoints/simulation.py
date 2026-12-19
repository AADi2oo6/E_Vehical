import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.simulation import (
    SimulationRequest,
    SimulationRunListResponse,
    SimulationRunResponse,
)
from app.services.simulation_service import (
    cancel_simulation_run,
    list_simulation_runs,
    run_simulation,
)

router = APIRouter(prefix="/simulation", tags=["Digital Twin & Simulation"])


@router.post("/run", response_model=SimulationRunResponse)
def post_simulation_run(
    payload: SimulationRequest,
    db: Session = Depends(get_db),
) -> SimulationRunResponse:
    return run_simulation(session=db, req=payload)


@router.get("/runs", response_model=SimulationRunListResponse)
def get_simulation_runs(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> SimulationRunListResponse:
    return list_simulation_runs(session=db, limit=limit)


@router.post("/runs/{run_id}/cancel", response_model=SimulationRunResponse)
def post_cancel_simulation(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> SimulationRunResponse:
    return cancel_simulation_run(session=db, run_id=run_id)

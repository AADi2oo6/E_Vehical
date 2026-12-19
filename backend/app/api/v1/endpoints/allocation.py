import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.allocation import (
    AllocationCandidatesResponse,
    AllocationOptimizeRequest,
    AllocationReviewRequest,
    AllocationRunListResponse,
    AllocationRunResponse,
)
from app.services.allocation_service import (
    approve_allocation_run,
    get_allocation_candidates,
    get_allocation_run,
    list_allocation_runs,
    optimize_allocation,
    reject_allocation_run,
)

router = APIRouter(prefix="/allocation", tags=["Smart Allocation"])


@router.get(
    "/candidates",
    response_model=AllocationCandidatesResponse,
    summary="List unassigned deliveries, vehicles, and pair feasibility checks",
)
def allocation_candidates(db: Session = Depends(get_db)) -> AllocationCandidatesResponse:
    return get_allocation_candidates(session=db)


@router.post(
    "/optimize",
    response_model=AllocationRunResponse,
    summary="Run OR-Tools CP-SAT vehicle allocation (pending manager approval)",
)
def run_allocation_optimization(
    payload: AllocationOptimizeRequest,
    db: Session = Depends(get_db),
) -> AllocationRunResponse:
    return optimize_allocation(session=db, payload=payload)


@router.get(
    "/runs",
    response_model=AllocationRunListResponse,
    summary="List persisted allocation optimization runs",
)
def allocation_runs(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> AllocationRunListResponse:
    return list_allocation_runs(session=db, limit=limit)


@router.get(
    "/runs/{run_id}",
    response_model=AllocationRunResponse,
    summary="Get allocation run result by ID",
)
def allocation_run_detail(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> AllocationRunResponse:
    return get_allocation_run(session=db, run_id=run_id)


@router.post(
    "/runs/{run_id}/approve",
    response_model=AllocationRunResponse,
    summary="Approve pending allocation run and activate delivery assignments",
)
def approve_run(
    run_id: uuid.UUID,
    payload: AllocationReviewRequest,
    db: Session = Depends(get_db),
) -> AllocationRunResponse:
    return approve_allocation_run(
        session=db,
        run_id=run_id,
        reviewer_note=payload.reviewer_note,
    )


@router.post(
    "/runs/{run_id}/reject",
    response_model=AllocationRunResponse,
    summary="Reject pending allocation run without activating assignments",
)
def reject_run(
    run_id: uuid.UUID,
    payload: AllocationReviewRequest,
    db: Session = Depends(get_db),
) -> AllocationRunResponse:
    return reject_allocation_run(
        session=db,
        run_id=run_id,
        reviewer_note=payload.reviewer_note,
    )

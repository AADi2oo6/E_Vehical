import uuid

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.vehicle import VehicleStatus
from app.schemas.csv_import import CsvCommitResponse, CsvPreviewResponse
from app.schemas.vehicle import (
    VehicleCreateRequest,
    VehicleDetailResponse,
    VehicleListResponse,
    VehicleUpdateRequest,
)
from app.services.vehicle_service import (
    commit_vehicles_csv,
    create_vehicle,
    delete_vehicle,
    get_vehicle_by_id,
    list_vehicles,
    preview_vehicles_csv,
    update_vehicle,
)

router = APIRouter(prefix="/vehicles", tags=["Fleet Vehicles"])


@router.get("", response_model=VehicleListResponse, summary="List fleet vehicles")
def get_vehicles(
    search: str | None = Query(default=None),
    vehicle_status: VehicleStatus | None = Query(default=None, alias="status"),
    depot: str | None = Query(default=None),
    sort_by: str = Query(default="updated_at"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> VehicleListResponse:
    return list_vehicles(
        session=db,
        search=search,
        status=vehicle_status,
        depot=depot,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )


@router.get("/{vehicle_id}", response_model=VehicleDetailResponse, summary="Get vehicle detail")
def get_vehicle(
    vehicle_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> VehicleDetailResponse:
    return get_vehicle_by_id(session=db, vehicle_id=vehicle_id)


@router.post(
    "",
    response_model=VehicleDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a vehicle",
)
def post_vehicle(
    payload: VehicleCreateRequest,
    db: Session = Depends(get_db),
) -> VehicleDetailResponse:
    return create_vehicle(session=db, payload=payload)


@router.patch(
    "/{vehicle_id}",
    response_model=VehicleDetailResponse,
    summary="Update a vehicle",
)
def patch_vehicle(
    vehicle_id: uuid.UUID,
    payload: VehicleUpdateRequest,
    db: Session = Depends(get_db),
) -> VehicleDetailResponse:
    return update_vehicle(session=db, vehicle_id=vehicle_id, payload=payload)


@router.delete(
    "/{vehicle_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a vehicle (blocked if assigned to active deliveries)",
)
def remove_vehicle(
    vehicle_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> Response:
    delete_vehicle(session=db, vehicle_id=vehicle_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/import/preview",
    response_model=CsvPreviewResponse,
    summary="Preview and validate vehicle CSV import",
)
async def preview_vehicle_import(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> CsvPreviewResponse:
    content = await file.read()
    return preview_vehicles_csv(session=db, content=content, filename=file.filename or "upload.csv")


@router.post(
    "/import/commit",
    response_model=CsvCommitResponse,
    summary="Commit validated vehicle CSV import with deduplication",
)
async def commit_vehicle_import(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> CsvCommitResponse:
    content = await file.read()
    return commit_vehicles_csv(session=db, content=content, filename=file.filename or "upload.csv")

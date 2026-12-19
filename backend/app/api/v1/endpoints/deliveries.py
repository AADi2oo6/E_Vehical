import uuid

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.delivery import DeliveryPriority, DeliveryStatus
from app.schemas.csv_import import CsvCommitResponse, CsvPreviewResponse
from app.schemas.delivery import (
    DeliveryCreateRequest,
    DeliveryDetailResponse,
    DeliveryListResponse,
    DeliveryUpdateRequest,
)
from app.services.delivery_service import (
    commit_deliveries_csv,
    create_delivery,
    delete_delivery,
    get_delivery_by_id,
    list_deliveries,
    preview_deliveries_csv,
    update_delivery,
)

router = APIRouter(prefix="/deliveries", tags=["Deliveries"])


@router.get("", response_model=DeliveryListResponse, summary="List deliveries")
def get_deliveries(
    search: str | None = Query(default=None),
    delivery_status: DeliveryStatus | None = Query(default=None, alias="status"),
    priority: DeliveryPriority | None = Query(default=None),
    sort_by: str = Query(default="earliest_delivery"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> DeliveryListResponse:
    return list_deliveries(
        session=db,
        search=search,
        status=delivery_status,
        priority=priority,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )


@router.get("/{delivery_id}", response_model=DeliveryDetailResponse, summary="Get delivery detail")
def get_delivery(
    delivery_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> DeliveryDetailResponse:
    return get_delivery_by_id(session=db, delivery_id=delivery_id)


@router.post(
    "",
    response_model=DeliveryDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a delivery",
)
def post_delivery(
    payload: DeliveryCreateRequest,
    db: Session = Depends(get_db),
) -> DeliveryDetailResponse:
    return create_delivery(session=db, payload=payload)


@router.patch(
    "/{delivery_id}",
    response_model=DeliveryDetailResponse,
    summary="Update a delivery",
)
def patch_delivery(
    delivery_id: uuid.UUID,
    payload: DeliveryUpdateRequest,
    db: Session = Depends(get_db),
) -> DeliveryDetailResponse:
    return update_delivery(session=db, delivery_id=delivery_id, payload=payload)


@router.delete(
    "/{delivery_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a delivery (blocked if assigned or in transit)",
)
def remove_delivery(
    delivery_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> Response:
    delete_delivery(session=db, delivery_id=delivery_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/import/preview",
    response_model=CsvPreviewResponse,
    summary="Preview and validate delivery CSV import",
)
async def preview_delivery_import(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> CsvPreviewResponse:
    content = await file.read()
    return preview_deliveries_csv(
        session=db, content=content, filename=file.filename or "upload.csv"
    )


@router.post(
    "/import/commit",
    response_model=CsvCommitResponse,
    summary="Commit validated delivery CSV import with deduplication",
)
async def commit_delivery_import(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> CsvCommitResponse:
    content = await file.read()
    return commit_deliveries_csv(
        session=db, content=content, filename=file.filename or "upload.csv"
    )

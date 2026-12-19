import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.session import get_db
from app.schemas.analytics import AnalyticsOverviewResponse
from app.services.analytics_service import (
    generate_analytics_csv,
    generate_analytics_pdf,
    get_analytics_overview,
)

router = APIRouter(prefix="/analytics", tags=["Analytics & Reports"])


def _verify_export_access(x_user_role: str | None = Header(default=None)) -> None:
    """Reject explicitly unauthorized roles on report export endpoints."""
    if x_user_role is not None and x_user_role.lower() not in {"admin", "dispatcher", "analyst"}:
        raise AppError(
            code="FORBIDDEN_EXPORT",
            message=f"Role '{x_user_role}' is not permitted to export reports.",
            status_code=403,
        )


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def analytics_overview(
    vehicle_id: uuid.UUID | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    run_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
) -> AnalyticsOverviewResponse:
    return get_analytics_overview(
        session=db,
        vehicle_id=vehicle_id,
        date_from=date_from,
        date_to=date_to,
        run_id=run_id,
    )


@router.get("/export/csv")
def export_csv(
    run_id: uuid.UUID | None = Query(default=None),
    _auth: None = Depends(_verify_export_access),
    db: Session = Depends(get_db),
) -> Response:
    overview = get_analytics_overview(session=db, run_id=run_id)
    content = generate_analytics_csv(overview)
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="voltroute-analytics.csv"'},
    )


@router.get("/export/pdf")
def export_pdf(
    run_id: uuid.UUID | None = Query(default=None),
    _auth: None = Depends(_verify_export_access),
    db: Session = Depends(get_db),
) -> Response:
    overview = get_analytics_overview(session=db, run_id=run_id)
    pdf_bytes = generate_analytics_pdf(overview)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="voltroute-analytics.pdf"'},
    )

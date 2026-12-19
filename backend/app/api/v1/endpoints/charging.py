import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.charging import (
    ChargerCreate,
    ChargerRead,
    ChargingScheduleRequest,
    ChargingScheduleResponse,
    ChargingSessionCreate,
    ChargingSessionRead,
    CoordinateJobRequest,
    CoordinateJobResponse,
    DurationEstimateRequest,
    DurationEstimateResponse,
    ReservationCreate,
    ReservationRead,
    StationCreate,
    StationDetail,
    StationListResponse,
    StationUpdate,
)
from app.services.charging_service import (
    add_charger,
    cancel_reservation,
    coordinate_assignment_route_charging,
    create_charging_session,
    create_reservation,
    create_station,
    delete_station,
    estimate_charging_duration,
    list_charging_sessions,
    list_reservations,
    list_stations,
    schedule_charging,
    update_station,
)

stations_router = APIRouter(prefix="/charging-stations", tags=["Charging Stations"])
charging_router = APIRouter(prefix="/charging", tags=["Charging Scheduler"])


@stations_router.get("", response_model=StationListResponse)
def get_stations(db: Session = Depends(get_db)) -> StationListResponse:
    return list_stations(session=db)


@stations_router.post("", response_model=StationDetail, status_code=status.HTTP_201_CREATED)
def post_station(payload: StationCreate, db: Session = Depends(get_db)) -> StationDetail:
    return create_station(session=db, payload=payload)


@stations_router.patch("/{station_id}", response_model=StationDetail)
def patch_station(
    station_id: uuid.UUID,
    payload: StationUpdate,
    db: Session = Depends(get_db),
) -> StationDetail:
    return update_station(session=db, station_id=station_id, payload=payload)


@stations_router.delete("/{station_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_station(station_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    delete_station(session=db, station_id=station_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@stations_router.post(
    "/{station_id}/chargers",
    response_model=ChargerRead,
    status_code=status.HTTP_201_CREATED,
)
def post_charger(
    station_id: uuid.UUID,
    payload: ChargerCreate,
    db: Session = Depends(get_db),
) -> ChargerRead:
    return add_charger(session=db, station_id=station_id, payload=payload)


@charging_router.post("/estimate-duration", response_model=DurationEstimateResponse)
def post_estimate_duration(
    payload: DurationEstimateRequest,
    db: Session = Depends(get_db),
) -> DurationEstimateResponse:
    return estimate_charging_duration(session=db, payload=payload)


@charging_router.post("/schedule", response_model=ChargingScheduleResponse)
def post_schedule(
    payload: ChargingScheduleRequest,
    db: Session = Depends(get_db),
) -> ChargingScheduleResponse:
    return schedule_charging(session=db, payload=payload)


@charging_router.post("/coordinate", response_model=CoordinateJobResponse)
def post_coordinate(
    payload: CoordinateJobRequest,
    db: Session = Depends(get_db),
) -> CoordinateJobResponse:
    return coordinate_assignment_route_charging(session=db, payload=payload)


@charging_router.get("/reservations", response_model=list[ReservationRead])
def get_reservations(db: Session = Depends(get_db)) -> list[ReservationRead]:
    return list_reservations(session=db)


@charging_router.post(
    "/reservations",
    response_model=ReservationRead,
    status_code=status.HTTP_201_CREATED,
)
def post_reservation(
    payload: ReservationCreate,
    db: Session = Depends(get_db),
) -> ReservationRead:
    return create_reservation(session=db, payload=payload)


@charging_router.delete("/reservations/{reservation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reservation(reservation_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    cancel_reservation(session=db, reservation_id=reservation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@charging_router.get("/sessions", response_model=list[ChargingSessionRead])
def get_sessions(db: Session = Depends(get_db)) -> list[ChargingSessionRead]:
    return list_charging_sessions(session=db)


@charging_router.post(
    "/sessions",
    response_model=ChargingSessionRead,
    status_code=status.HTTP_201_CREATED,
)
def post_session(
    payload: ChargingSessionCreate,
    db: Session = Depends(get_db),
) -> ChargingSessionRead:
    return create_charging_session(session=db, payload=payload)

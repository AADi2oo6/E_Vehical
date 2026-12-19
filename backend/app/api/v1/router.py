from fastapi import APIRouter

from app.api.v1.endpoints import (
    allocation,
    analytics,
    auth,
    battery,
    charging,
    dashboard,
    deliveries,
    health,
    routing,
    simulation,
    vehicles,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(vehicles.router)
api_router.include_router(deliveries.router)
api_router.include_router(allocation.router)
api_router.include_router(routing.router)
api_router.include_router(battery.router)
api_router.include_router(charging.stations_router)
api_router.include_router(charging.charging_router)
api_router.include_router(simulation.router)
api_router.include_router(analytics.router)

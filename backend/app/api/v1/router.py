from fastapi import APIRouter

from app.api.v1.endpoints import allocation, dashboard, deliveries, health, vehicles

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(dashboard.router)
api_router.include_router(vehicles.router)
api_router.include_router(deliveries.router)
api_router.include_router(allocation.router)

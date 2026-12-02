from fastapi import APIRouter

from app.api.v1 import (
    admin_bookings,
    admin_services,
    auth,
    bookings,
    catalog,
    health,
    live,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(catalog.router)
api_router.include_router(bookings.router)
api_router.include_router(admin_services.router)
api_router.include_router(admin_bookings.router)
api_router.include_router(users.router)
api_router.include_router(live.router)

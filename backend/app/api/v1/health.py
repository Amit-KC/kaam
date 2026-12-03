from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import SessionDep

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    summary="Readiness: the API is up and can reach the database",
)
async def health(session: SessionDep) -> dict[str, str]:
    await session.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}


@router.get(
    "/health/live",
    summary="Liveness: the API process is up (no database query)",
    description=(
        "For frequent pingers (platform health checks, uptime monitors). It doesn't touch the "
        "database, so a scale-to-zero database can still sleep between real requests."
    ),
)
async def live() -> dict[str, str]:
    return {"status": "ok"}

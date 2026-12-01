import logging
import re
from datetime import date
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import CATALOG_NAMESPACE, cache
from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.models import Service, User
from app.repositories.service_repository import ServiceFilters, ServiceRepository
from app.schemas.booking import DaySlots, SlotRead
from app.schemas.catalog import (
    AreaRead,
    CategoryBrief,
    CategoryRead,
    ServiceAdminRead,
    ServiceCreate,
    ServiceDetail,
    ServiceListItem,
    ServiceUpdate,
)
from app.schemas.common import Page
from app.services.availability_service import TZ, AvailabilityService, ServiceSpec

logger = logging.getLogger(__name__)


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:120] or "service"


class CatalogService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.services = ServiceRepository(session)

    # ---- public, cached ------------------------------------------------------

    async def list_public(
        self,
        filters: ServiceFilters,
        *,
        sort: str,
        page: int,
        page_size: int,
        available_today: bool = False,
    ) -> tuple[dict[str, Any], bool]:
        filters.is_active = True  # customers never see inactive services

        async def load() -> Page[ServiceListItem]:
            rows, total = await self.services.search(
                filters, sort=sort, page=page, page_size=page_size, count_cancelled=False
            )
            items = [ServiceListItem.model_validate(s) for s, _ in rows]
            return Page.build(items, total, page, page_size)

        if available_today:
            # Availability changes with every booking, so this variant is computed live.
            specs = [ServiceSpec(*row) for row in await self.services.active_specs()]
            filters.ids = await AvailabilityService(self.session).services_available_today(specs)
            return jsonable_encoder(await load()), False

        params = {"f": filters.__dict__, "sort": sort, "page": page, "size": page_size}
        return await cache.get_or_set(CATALOG_NAMESPACE, "services", params, load)

    async def get_public(self, ref: str) -> tuple[dict[str, Any], bool]:
        """Cached service detail plus a live `next_available_at`."""
        data, hit = await self._cached_detail(ref)
        next_at = await AvailabilityService(self.session).next_available(self._spec(data))
        return {**data, "next_available_at": jsonable_encoder(next_at)}, hit

    async def day_slots(self, ref: str, day: date) -> DaySlots:
        data, _ = await self._cached_detail(ref)
        availability = AvailabilityService(self.session)
        availability.validate_day(day)
        spec = self._spec(data)
        slots = await availability.day_slots(spec, day)
        return DaySlots(
            date=day,
            service_id=spec.id,
            duration_minutes=spec.duration_minutes,
            timezone=str(TZ),
            slots=[
                SlotRead(
                    start=s.start,
                    end=s.end,
                    label=s.start.astimezone(TZ).strftime("%H:%M"),
                    available=s.available,
                    reason=s.reason,  # type: ignore[arg-type]
                )
                for s in slots
            ],
        )

    async def _cached_detail(self, ref: str) -> tuple[dict[str, Any], bool]:
        async def load() -> ServiceDetail:
            service = await self._get_by_ref(ref)
            if service is None or not service.is_active:
                raise NotFoundError("Service not found.")
            return ServiceDetail.model_validate(service)

        return await cache.get_or_set(CATALOG_NAMESPACE, "service", {"ref": ref}, load)

    @staticmethod
    def _spec(data: dict[str, Any]) -> ServiceSpec:
        return ServiceSpec(data["id"], data["category"]["id"], data["duration_minutes"])

    async def list_categories(self) -> tuple[list[dict[str, Any]], bool]:
        async def load() -> list[CategoryRead]:
            rows = await self.services.categories_with_counts()
            return [
                CategoryRead(**CategoryBrief.model_validate(c).model_dump(), service_count=n)
                for c, n in rows
            ]

        return await cache.get_or_set(CATALOG_NAMESPACE, "categories", {}, load)

    async def list_areas(self) -> tuple[list[dict[str, Any]], bool]:
        async def load() -> list[AreaRead]:
            return [AreaRead.model_validate(a) for a in await self.services.areas()]

        return await cache.get_or_set(CATALOG_NAMESPACE, "areas", {}, load, ttl=3600)

    # ---- admin ---------------------------------------------------------------

    async def list_admin(
        self, filters: ServiceFilters, *, sort: str, page: int, page_size: int
    ) -> Page[ServiceAdminRead]:
        rows, total = await self.services.search(filters, sort=sort, page=page, page_size=page_size)
        items = [
            ServiceAdminRead.model_validate(s).model_copy(update={"booking_count": n})
            for s, n in rows
        ]
        return Page.build(items, total, page, page_size)

    async def get_admin(self, service_id: int) -> ServiceAdminRead:
        service = await self._get_or_404(service_id)
        count = await self.services.booking_count(service_id)
        return ServiceAdminRead.model_validate(service).model_copy(update={"booking_count": count})

    async def create(self, data: ServiceCreate, actor: User) -> ServiceAdminRead:
        await self._ensure_category(data.category_id)
        await self._ensure_unique_name(data.category_id, data.name)
        service = self.services.add(
            Service(**data.model_dump(), slug=await self._unique_slug(data.name))
        )
        await self._commit_translating_conflicts()
        await cache.invalidate(CATALOG_NAMESPACE)
        logger.info("Service created id=%s by user_id=%s", service.id, actor.id)
        return await self.get_admin(service.id)

    async def update(self, service_id: int, data: ServiceUpdate, actor: User) -> ServiceAdminRead:
        service = await self._get_or_404(service_id)
        changes = data.model_dump(exclude_unset=True)

        category_id = changes.get("category_id", service.category_id)
        name = changes.get("name", service.name)
        if "category_id" in changes:
            await self._ensure_category(category_id)
        if "name" in changes or "category_id" in changes:
            await self._ensure_unique_name(category_id, name, exclude_id=service.id)
        if "name" in changes and changes["name"] != service.name:
            service.slug = await self._unique_slug(name, exclude_id=service.id)

        for field, value in changes.items():
            setattr(service, field, value)
        await self._commit_translating_conflicts()
        await cache.invalidate(CATALOG_NAMESPACE)
        logger.info(
            "Service updated id=%s fields=%s by user_id=%s",
            service.id,
            sorted(changes),
            actor.id,
        )
        return await self.get_admin(service.id)

    async def delete(self, service_id: int, actor: User) -> None:
        service = await self._get_or_404(service_id)
        count = await self.services.booking_count(service_id)
        if count:
            raise ConflictError(
                f"This service has {count} bookings. Deactivate it instead to keep their history.",
                code="service_has_bookings",
                details={"booking_count": count},
            )
        await self.services.delete(service)
        try:
            await self.session.commit()
        except IntegrityError as exc:  # a booking arrived between the check and the delete
            await self.session.rollback()
            raise ConflictError(
                "This service has bookings. Deactivate it instead.", code="service_has_bookings"
            ) from exc
        await cache.invalidate(CATALOG_NAMESPACE)
        logger.info("Service deleted id=%s by user_id=%s", service_id, actor.id)

    # ---- helpers -------------------------------------------------------------

    async def _get_by_ref(self, ref: str) -> Service | None:
        if ref.isdigit():
            return await self.services.get(int(ref))
        return await self.services.get_by_slug(ref)

    async def _get_or_404(self, service_id: int) -> Service:
        service = await self.services.get(service_id)
        if service is None:
            raise NotFoundError("Service not found.")
        return service

    async def _ensure_category(self, category_id: int) -> None:
        if not await self.services.category_exists(category_id):
            raise InvalidInputError(
                "That category doesn't exist.",
                code="invalid_category",
                details=[{"field": "category_id", "message": "Unknown category"}],
            )

    async def _ensure_unique_name(
        self, category_id: int, name: str, exclude_id: int | None = None
    ) -> None:
        if await self.services.name_taken(category_id, name, exclude_id):
            raise ConflictError(
                "A service with this name already exists in that category.",
                code="service_name_taken",
            )

    async def _unique_slug(self, name: str, exclude_id: int | None = None) -> str:
        base = slugify(name)
        slug, n = base, 2
        while await self.services.slug_taken(slug, exclude_id):
            slug, n = f"{base}-{n}", n + 1
        return slug

    async def _commit_translating_conflicts(self) -> None:
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError(
                "A service with this name already exists.", code="service_name_taken"
            ) from exc

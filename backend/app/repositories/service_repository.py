from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models import Area, Booking, BookingStatus, Category, Service
from app.repositories.base import count_rows, page_bounds, sort_clause


@dataclass
class ServiceFilters:
    search: str | None = None
    category_slugs: list[str] = field(default_factory=list)
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    is_active: bool | None = None
    ids: set[int] | None = None


class ServiceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ---- reads -------------------------------------------------------------

    async def get(self, service_id: int, *, with_category: bool = True) -> Service | None:
        options = [joinedload(Service.category)] if with_category else []
        # populate_existing: refresh an already-loaded instance (e.g. after a category change).
        return await self.session.get(Service, service_id, options=options, populate_existing=True)

    async def get_by_slug(self, slug: str) -> Service | None:
        stmt = select(Service).options(joinedload(Service.category)).where(Service.slug == slug)
        return await self.session.scalar(stmt)

    async def slug_taken(self, slug: str, exclude_id: int | None = None) -> bool:
        stmt = select(Service.id).where(Service.slug == slug)
        if exclude_id is not None:
            stmt = stmt.where(Service.id != exclude_id)
        return await self.session.scalar(select(stmt.exists())) or False

    async def name_taken(self, category_id: int, name: str, exclude_id: int | None = None) -> bool:
        stmt = select(Service.id).where(
            Service.category_id == category_id, func.lower(Service.name) == name.lower()
        )
        if exclude_id is not None:
            stmt = stmt.where(Service.id != exclude_id)
        return await self.session.scalar(select(stmt.exists())) or False

    async def booking_count(self, service_id: int) -> int:
        stmt = select(func.count(Booking.id)).where(Booking.service_id == service_id)
        return (await self.session.scalar(stmt)) or 0

    async def search(
        self,
        filters: ServiceFilters,
        *,
        sort: str,
        page: int,
        page_size: int,
        count_cancelled: bool = True,
    ) -> tuple[list[tuple[Service, int]], int]:
        """Return ([(service, booking_count)], total). One query for rows, one for the total."""
        counts = select(Booking.service_id, func.count(Booking.id).label("n")).group_by(
            Booking.service_id
        )
        if not count_cancelled:
            counts = counts.where(Booking.status != BookingStatus.CANCELLED)
        counts_sq = counts.subquery()
        booking_count = func.coalesce(counts_sq.c.n, 0).label("booking_count")

        stmt: Select[Any] = (
            select(Service, booking_count)
            .join(Service.category)
            .outerjoin(counts_sq, counts_sq.c.service_id == Service.id)
            .options(joinedload(Service.category))
        )
        stmt = self._apply_filters(stmt, filters)

        total = await count_rows(self.session, stmt)
        columns: dict[str, Any] = {
            "name": Service.name,
            "price": Service.price,
            "duration": Service.duration_minutes,
            "created_at": Service.created_at,
            "booking_count": booking_count,
            "category": Category.sort_order,
        }
        if sort == "recommended":
            order = [booking_count.desc(), Category.sort_order.asc(), Service.name.asc()]
        else:
            order = sort_clause(sort, columns)
        offset, limit = page_bounds(page, page_size)
        stmt = stmt.order_by(*order, Service.id).offset(offset).limit(limit)
        rows = (await self.session.execute(stmt)).all()
        return [(row[0], row[1]) for row in rows], total

    @staticmethod
    def _apply_filters(stmt: Select[Any], f: ServiceFilters) -> Select[Any]:
        if f.is_active is not None:
            stmt = stmt.where(Service.is_active.is_(f.is_active))
        if f.ids is not None:
            stmt = stmt.where(Service.id.in_(f.ids))
        if f.category_slugs:
            stmt = stmt.where(Category.slug.in_(f.category_slugs))
        if f.min_price is not None:
            stmt = stmt.where(Service.price >= f.min_price)
        if f.max_price is not None:
            stmt = stmt.where(Service.price <= f.max_price)
        if f.search:
            pattern = f"%{f.search.strip()}%"
            stmt = stmt.where(
                or_(
                    Service.name.ilike(pattern),
                    Service.description.ilike(pattern),
                    Category.name.ilike(pattern),
                )
            )
        return stmt

    async def active_specs(self) -> list[tuple[int, int, int]]:
        """(id, category_id, duration_minutes) for every active service."""
        stmt = select(Service.id, Service.category_id, Service.duration_minutes).where(
            Service.is_active.is_(True)
        )
        return [(r[0], r[1], r[2]) for r in (await self.session.execute(stmt)).all()]

    # ---- reference data ----------------------------------------------------

    async def categories_with_counts(self) -> list[tuple[Category, int]]:
        n = func.count(Service.id).filter(Service.is_active.is_(True)).label("n")
        stmt = (
            select(Category, n)
            .outerjoin(Service, Service.category_id == Category.id)
            .group_by(Category.id)
            .order_by(Category.sort_order, Category.name)
        )
        return [(row[0], row[1]) for row in (await self.session.execute(stmt)).all()]

    async def category_exists(self, category_id: int) -> bool:
        return await self.session.get(Category, category_id) is not None

    async def areas(self) -> list[Area]:
        return list(await self.session.scalars(select(Area).order_by(Area.sort_order, Area.name)))

    # ---- writes ------------------------------------------------------------

    def add(self, service: Service) -> Service:
        self.session.add(service)
        return service

    async def delete(self, service: Service) -> None:
        await self.session.delete(service)

from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Booking, User, UserRole
from app.repositories.base import count_rows, page_bounds, sort_clause


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        return await self.session.scalar(select(User).where(User.email == email.lower()))

    async def email_exists(self, email: str) -> bool:
        stmt = select(select(User.id).where(User.email == email.lower()).exists())
        return bool(await self.session.scalar(stmt))

    def add(self, user: User) -> User:
        self.session.add(user)
        return user

    async def list_with_booking_counts(
        self,
        *,
        page: int,
        page_size: int,
        sort: str,
        role: UserRole | None = None,
        search: str | None = None,
    ) -> tuple[list[tuple[User, int]], int]:
        booking_count = func.count(Booking.id).label("booking_count")
        stmt = (
            select(User, booking_count)
            .outerjoin(Booking, Booking.customer_id == User.id)
            .group_by(User.id)
        )
        if role is not None:
            stmt = stmt.where(User.role == role)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(or_(User.full_name.ilike(pattern), User.email.ilike(pattern)))

        total = await count_rows(self.session, stmt)
        columns: dict[str, Any] = {
            "created_at": User.created_at,
            "full_name": User.full_name,
            "email": User.email,
            "booking_count": booking_count,
        }
        offset, limit = page_bounds(page, page_size)
        stmt = stmt.order_by(*sort_clause(sort, columns), User.id).offset(offset).limit(limit)
        rows = (await self.session.execute(stmt)).all()
        return [(row[0], row[1]) for row in rows], total

    async def booking_count(self, user_id: int) -> int:
        stmt = select(func.count(Booking.id)).where(Booking.customer_id == user_id)
        return (await self.session.scalar(stmt)) or 0

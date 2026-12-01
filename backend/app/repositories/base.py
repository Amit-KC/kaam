from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement


def sort_clause(sort: str, columns: dict[str, Any]) -> list[ColumnElement[Any]]:
    """Translate 'field' / '-field' into ORDER BY clauses. `sort` is pre-validated by the API."""
    descending = sort.startswith("-")
    column = columns[sort.lstrip("-")]
    return [column.desc().nulls_last() if descending else column.asc().nulls_last()]


async def count_rows(session: AsyncSession, stmt: Select[Any]) -> int:
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    return (await session.scalar(count_stmt)) or 0


def page_bounds(page: int, page_size: int) -> tuple[int, int]:
    return (page - 1) * page_size, page_size

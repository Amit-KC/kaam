from sqlalchemy import Boolean, Column, ForeignKey, String, Table, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.catalog import Category

technician_skills = Table(
    "technician_skills",
    Base.metadata,
    Column(
        "technician_id",
        ForeignKey("technicians.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "category_id",
        ForeignKey("categories.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)


class Technician(TimestampMixin, Base):
    __tablename__ = "technicians"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())

    skills: Mapped[list[Category]] = relationship(
        secondary=technician_skills, back_populates="technicians", lazy="raise"
    )

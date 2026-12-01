from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.catalog import Area, Service
from app.models.enums import ACTIVE_BOOKING_STATUSES, BookingStatus, booking_status_enum
from app.models.technician import Technician
from app.models.user import User

_ACTIVE_STATUS_SQL = ", ".join(f"'{s.value}'" for s in ACTIVE_BOOKING_STATUSES)


class Booking(TimestampMixin, Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("scheduled_end > scheduled_start", name="schedule_order"),
        CheckConstraint("price >= 0", name="price_non_negative"),
        # A technician can't be in two places at once: active bookings must not overlap.
        ExcludeConstraint(
            ("technician_id", "="),
            (text("tstzrange(scheduled_start, scheduled_end, '[)')"), "&&"),
            name="ex_bookings_technician_no_overlap",
            using="gist",
            where=text(f"status IN ({_ACTIVE_STATUS_SQL})"),
        ),
        # A customer can't hold two overlapping active bookings (also stops double submits).
        ExcludeConstraint(
            ("customer_id", "="),
            (text("tstzrange(scheduled_start, scheduled_end, '[)')"), "&&"),
            name="ex_bookings_customer_no_overlap",
            using="gist",
            where=text(f"status IN ({_ACTIVE_STATUS_SQL})"),
        ),
        Index("ix_bookings_customer_id_scheduled_start", "customer_id", "scheduled_start"),
        Index("ix_bookings_status_scheduled_start", "status", "scheduled_start"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    service_id: Mapped[int] = mapped_column(
        ForeignKey("services.id", ondelete="RESTRICT"), index=True
    )
    technician_id: Mapped[int] = mapped_column(ForeignKey("technicians.id", ondelete="RESTRICT"))
    area_id: Mapped[int] = mapped_column(ForeignKey("areas.id", ondelete="RESTRICT"), index=True)

    address_line: Mapped[str] = mapped_column(String(255))
    notes: Mapped[str | None] = mapped_column(Text)
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[BookingStatus] = mapped_column(
        booking_status_enum,
        default=BookingStatus.PENDING,
        server_default=BookingStatus.PENDING.value,
    )
    status_changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    # Price snapshot at booking time, so later catalogue price changes don't rewrite history.
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    customer: Mapped[User] = relationship(
        back_populates="bookings", foreign_keys=[customer_id], lazy="raise"
    )
    service: Mapped[Service] = relationship(lazy="raise")
    technician: Mapped[Technician] = relationship(lazy="raise")
    area: Mapped[Area] = relationship(lazy="raise")
    status_history: Mapped[list["BookingStatusHistory"]] = relationship(
        back_populates="booking",
        cascade="all, delete-orphan",
        order_by="BookingStatusHistory.created_at",
        lazy="raise",
    )


class BookingStatusHistory(Base):
    __tablename__ = "booking_status_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"), index=True
    )
    from_status: Mapped[BookingStatus | None] = mapped_column(booking_status_enum)
    to_status: Mapped[BookingStatus] = mapped_column(booking_status_enum)
    changed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    booking: Mapped[Booking] = relationship(back_populates="status_history", lazy="raise")
    changed_by: Mapped[User | None] = relationship(lazy="raise")

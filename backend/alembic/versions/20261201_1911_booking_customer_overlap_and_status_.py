"""booking customer overlap and status_changed_at

Revision ID: 1f211c3cd4b5
Revises: 583d2ead52bd
Create Date: 2026-12-01 19:11:29.768410

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "1f211c3cd4b5"
down_revision: str | Sequence[str] | None = "583d2ead52bd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "bookings",
        sa.Column(
            "status_changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.execute(
        """
        UPDATE bookings b
        SET status_changed_at = h.last_change
        FROM (
            SELECT booking_id, max(created_at) AS last_change
            FROM booking_status_history GROUP BY booking_id
        ) h
        WHERE h.booking_id = b.id
        """
    )
    op.execute(
        """
        ALTER TABLE bookings ADD CONSTRAINT ex_bookings_customer_no_overlap
        EXCLUDE USING gist (
            customer_id WITH =,
            tstzrange(scheduled_start, scheduled_end, '[)') WITH &&
        )
        WHERE (status IN ('PENDING', 'CONFIRMED', 'IN_PROGRESS'))
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("ALTER TABLE bookings DROP CONSTRAINT ex_bookings_customer_no_overlap")
    op.drop_column("bookings", "status_changed_at")

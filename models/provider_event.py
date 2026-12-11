"""Database model for provider webhook events and processing state."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, JSON, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import DateTime, JSON, String, Uuid, UniqueConstraint, func

from core.database import Base


class ProviderEvent(Base):
    """A provider event persisted for tracking and duplicate detection."""

    __tablename__ = "provider_events"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    event_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    payload: Mapped[dict[str, object]] = mapped_column(
        JSON,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        nullable=False
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    __table_args__ = (
        UniqueConstraint(
            "provider",
            "event_id",
            name="uq_provider_event"
        ),
    )
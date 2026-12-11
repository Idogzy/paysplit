"""Database model for an individual beneficiary transfer."""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base


class Transfer(Base):
    """A provider transfer generated from a beneficiary allocation."""

    __tablename__ = "transfers"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    execution_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("split_executions.id"),
        nullable=False,
        index=True
    )

    split_rule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("split_rules.id"),
        nullable=False
    )

    beneficiary_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("beneficiaries.id"),
        nullable=False
    )

    provider_reference: Mapped[str | None] = mapped_column(
        String(255),
        unique=True,
        nullable=True
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False
    )

    amount_kobo: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        default="NGN",
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False
    )

    retry_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False
    )

    failure_reason: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
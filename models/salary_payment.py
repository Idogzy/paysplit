"""Database model for a salary payment received through a provider."""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base


class SalaryPayment(Base):
    """A confirmed or pending salary payment associated with a user."""

    __tablename__ = "salary_payments"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    salary_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("salary_accounts.id"),
        nullable=False
    )

    provider_reference: Mapped[str] = mapped_column(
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
        String(20),
        default="pending",
        nullable=False
    )

    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
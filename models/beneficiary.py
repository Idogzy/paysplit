"""Database model for a user's bank-transfer beneficiary."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Boolean, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base


class Beneficiary(Base):
    """A user-owned bank account destination for split transfers."""

    __tablename__ = "beneficiaries"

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

    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    bank_name: Mapped[str] = mapped_column(String(100), nullable=False)
    bank_code: Mapped[str] = mapped_column(String(10), nullable=False)
    account_number: Mapped[str] = mapped_column(String(20), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )
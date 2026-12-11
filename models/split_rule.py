"""Database model for a user's wallet or beneficiary allocation rule."""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
    func,
    text
)
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base


class SplitRule(Base):
    """An ordered fixed-amount or percentage allocation instruction."""

    __tablename__ = "split_rules"

    __table_args__ = (
        CheckConstraint(
            "(wallet_id IS NOT NULL AND beneficiary_id IS NULL) OR "
            "(wallet_id IS NULL AND beneficiary_id IS NOT NULL)",
            name="check_rule_destination"
        ),
        CheckConstraint(
            "(allocation_type = 'fixed' AND fixed_amount_kobo > 0 "
            "AND percentage_basis_points IS NULL) OR "
            "(allocation_type = 'percentage' AND fixed_amount_kobo IS NULL "
            "AND percentage_basis_points BETWEEN 1 AND 10000)",
            name="check_rule_allocation"
        ),
        CheckConstraint(
            "priority BETWEEN 1 AND 10",
            name="check_rule_priority"
        ),
        Index(
            "uq_split_rules_active_wallet",
            "wallet_id",
            unique=True,
            postgresql_where=text(
                "is_active IS TRUE AND wallet_id IS NOT NULL"
            )
        ),
        Index(
            "uq_split_rules_active_beneficiary",
            "beneficiary_id",
            unique=True,
            postgresql_where=text(
                "is_active IS TRUE AND beneficiary_id IS NOT NULL"
            )
        )
    )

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

    wallet_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("wallets.id"),
        nullable=True
    )

    beneficiary_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("beneficiaries.id"),
        nullable=True
    )

    allocation_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    fixed_amount_kobo: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True
    )

    percentage_basis_points: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    priority: Mapped[int] = mapped_column(Integer, nullable=False)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
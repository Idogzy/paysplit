"""Database model for immutable debit and credit ledger entries."""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Uuid,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base


class LedgerEntry(Base):
    """A positive-amount debit or credit posted to a ledger account."""

    __tablename__ = "ledger_entries"

    __table_args__ = (
        CheckConstraint(
            "entry_type IN ('debit', 'credit')",
            name="check_ledger_entry_type"
        ),
        CheckConstraint(
            "amount_kobo > 0",
            name="check_ledger_entry_amount_positive"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    ledger_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("ledger_accounts.id"),
        nullable=False,
        index=True
    )

    execution_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("split_executions.id"),
        nullable=True,
        index=True
    )

    transaction_reference: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True
    )

    entry_type: Mapped[str] = mapped_column(
        String(10),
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

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
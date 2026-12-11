"""Ledger updates for Monnify disbursement webhook events."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from models import (
    LedgerAccount,
    LedgerEntry,
    ProviderEvent,
    SplitExecution,
    Transfer,
)


async def get_ledger_account(
    db: AsyncSession,
    user_id,
    account_type: str
):
    """Lock and retrieve a user's non-wallet ledger account.

    Args:
        db: Database session holding the transaction.
        user_id: Owner of the ledger account.
        account_type: Ledger account type to locate.

    Returns:
        The locked matching ledger account.

    Raises:
        ValueError: If no matching account exists.
    """
    result = await db.execute(
        select(LedgerAccount)
        .where(
            LedgerAccount.user_id == user_id,
            LedgerAccount.account_type == account_type,
            LedgerAccount.wallet_id.is_(None)
        )
        .with_for_update()
    )

    account = result.scalar_one_or_none()

    if account is None:
        raise ValueError(f"Missing {account_type} ledger account")

    return account


async def process_disbursement_event(
    db: AsyncSession,
    event_type: str,
    event_data: dict
) -> str:
    """Apply a supported disbursement event to transfers and ledger state.

    The operation records a provider event, posts any required ledger entries,
    and updates the associated transfer and split execution in one transaction.

    Args:
        db: Database session used for the event transaction.
        event_type: Provider event identifier.
        event_data: Validated provider event payload.

    Returns:
        ``"processed"``, ``"ignored"``, or ``"duplicate"`` according to the
        event outcome.

    Raises:
        ValueError: If required event data, amount, transfer, or execution is
            invalid or missing.
    """

    allowed_events = {
        "SUCCESSFUL_DISBURSEMENT",
        "FAILED_DISBURSEMENT",
        "REVERSED_DISBURSEMENT"
    }

    if event_type not in allowed_events:
        return "ignored"

    reference = event_data.get("reference")
    transaction_reference = event_data.get("transactionReference")

    if not reference or not transaction_reference:
        raise ValueError("Missing transfer reference")

    if event_data.get("currency") != "NGN":
        raise ValueError("Unsupported transfer currency")

    try:
        amount = Decimal(str(event_data["amount"]))
        amount_kobo = amount * 100
    except (KeyError, InvalidOperation, TypeError):
        raise ValueError("Invalid transfer amount") from None

    if (
        not amount_kobo.is_finite()
        or amount_kobo <= 0
        or amount_kobo != amount_kobo.to_integral_value()
    ):
        raise ValueError("Invalid transfer amount")

    event_id = f"{event_type}:{transaction_reference}"

    existing_event = await db.execute(
        select(ProviderEvent).where(
            ProviderEvent.provider == "monnify",
            ProviderEvent.event_id == event_id
        )
    )

    if existing_event.scalar_one_or_none():
        return "duplicate"

    result = await db.execute(
        select(Transfer)
        .where(Transfer.idempotency_key == reference)
        .with_for_update()
    )

    transfer = result.scalar_one_or_none()

    if transfer is None:
        raise ValueError("Transfer not found")

    if transfer.amount_kobo != int(amount_kobo):
        raise ValueError("Transfer amount does not match")

    execution_result = await db.execute(
        select(SplitExecution).where(
            SplitExecution.id == transfer.execution_id
        )
    )

    execution = execution_result.scalar_one_or_none()

    if execution is None:
        raise ValueError("Split execution not found")

    user_id = execution.user_id
    now = datetime.now(timezone.utc)

    payable = await get_ledger_account(
        db, user_id, "beneficiary_payable"
    )

    clearing = await get_ledger_account(
        db, user_id, "provider_clearing"
    )

    collection = await get_ledger_account(
        db, user_id, "salary_collection"
    )

    ledger_reference = (
        f"disbursement:{transaction_reference}:{event_type}"
    )

    def add_entry(account, entry_type):
        """Queue a matching ledger entry for this disbursement event."""
        db.add(
            LedgerEntry(
                ledger_account_id=account.id,
                execution_id=execution.id,
                transaction_reference=ledger_reference,
                entry_type=entry_type,
                amount_kobo=transfer.amount_kobo,
                currency="NGN"
            )
        )

    event_status = "processed"

    if event_type == "SUCCESSFUL_DISBURSEMENT":

        if transfer.status == "reversed":
            event_status = "ignored"

        else:
            if transfer.status == "failed":
                # Restore the prior failed-transfer reversal before posting
                # the successful settlement between payable and clearing.
                add_entry(collection, "debit")
                add_entry(payable, "credit")

            if transfer.status != "success":
                add_entry(payable, "debit")
                add_entry(clearing, "credit")

            transfer.status = "success"
            transfer.provider_reference = transaction_reference
            transfer.failure_reason = None

    elif event_type == "FAILED_DISBURSEMENT":

        if transfer.status in {"success", "reversed", "failed"}:
            event_status = "ignored"

        else:
            add_entry(payable, "debit")
            add_entry(collection, "credit")

            transfer.status = "failed"
            transfer.provider_reference = transaction_reference
            transfer.failure_reason = (
                event_data.get("transactionDescription")
                or "Monnify reported a failed transfer"
            )[:500]

    elif event_type == "REVERSED_DISBURSEMENT":

        if transfer.status == "success":
            add_entry(clearing, "debit")
            add_entry(collection, "credit")

            transfer.status = "reversed"
            transfer.provider_reference = transaction_reference

        elif transfer.status in {
            "pending",
            "processing",
            "pending_authorization"
        }:
            add_entry(payable, "debit")
            add_entry(collection, "credit")

            transfer.status = "reversed"
            transfer.provider_reference = transaction_reference

        else:
            event_status = "ignored"

    transfer.updated_at = now

    db.add(
        ProviderEvent(
            provider="monnify",
            event_id=event_id,
            event_type=event_type,
            payload=event_data,
            status=event_status,
            processed_at=now
        )
    )

    if event_status == "ignored":
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            return "duplicate"

        return "ignored"

    await db.flush()

    transfers_result = await db.execute(
        select(Transfer).where(
            Transfer.execution_id == execution.id
        )
    )

    transfers = list(transfers_result.scalars().all())

    pending = any(
        item.status in {
            "pending",
            "processing",
            "pending_authorization"
        }
        for item in transfers
    )

    successful = any(
        item.status == "success"
        for item in transfers
    )

    unsuccessful = any(
        item.status in {"failed", "reversed"}
        for item in transfers
    )

    wallet_result = await db.execute(
        select(LedgerEntry.id)
        .join(
            LedgerAccount,
            LedgerEntry.ledger_account_id == LedgerAccount.id
        )
        .where(
            LedgerEntry.execution_id == execution.id,
            LedgerEntry.entry_type == "credit",
            LedgerAccount.wallet_id.is_not(None)
        )
        .limit(1)
    )

    wallet_allocated = wallet_result.scalar_one_or_none() is not None
    successful = successful or wallet_allocated

    if pending:
        execution.status = "pending"
        execution.completed_at = None

    elif successful and (
        unsuccessful or execution.has_skipped_allocations
    ):
        execution.status = "partially_completed"
        execution.completed_at = now

    elif successful:
        execution.status = "completed"
        execution.completed_at = now

    elif unsuccessful:
        execution.status = "failed"
        execution.completed_at = now

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        return "duplicate"
    except Exception:
        await db.rollback()
        raise

    return "processed"

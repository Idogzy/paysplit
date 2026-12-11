
"""Preview and execute user-initiated salary balance splits."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from models import (
    Beneficiary,
    LedgerAccount,
    LedgerEntry,
    SalaryAccount,
    SplitExecution,
    SplitRule,
    Transfer,
    Wallet
)
from services.allocation import calculate_allocations
from services.split_executions import get_or_create_ledger_account


async def get_manual_split_preview(
    db: AsyncSession,
    user_id: UUID,
    lock: bool = False
) -> dict:
    """Build a split preview from current balance, rules, and destinations.

    Args:
        db: Database session used for all preview queries.
        user_id: Owner whose salary balance and rules are evaluated.
        lock: Whether to lock the salary and collection accounts for execution.

    Returns:
        A mapping with account state, available and allocated amounts,
        allocation details, eligible rules, and destination objects.

    Raises:
        ValueError: If the user has no salary account or it is inactive.
    """

    salary_query = select(SalaryAccount).where(
        SalaryAccount.user_id == user_id
    )

    if lock:
        salary_query = salary_query.with_for_update()

    salary_result = await db.execute(salary_query)
    salary_account = salary_result.scalar_one_or_none()

    if salary_account is None:
        raise ValueError("Salary account not found")

    if not salary_account.is_active:
        raise ValueError("Salary account is inactive")

    collection_query = select(LedgerAccount).where(
        LedgerAccount.user_id == user_id,
        LedgerAccount.account_type == "salary_collection",
        LedgerAccount.wallet_id.is_(None)
    )

    if lock:
        collection_query = collection_query.with_for_update()

    collection_result = await db.execute(collection_query)
    collection_account = collection_result.scalar_one_or_none()

    if collection_account is None:
        available = 0
    else:
        balance_result = await db.execute(
            select(
                func.coalesce(
                    func.sum(
                        case(
                            (
                                LedgerEntry.entry_type == "credit",
                                LedgerEntry.amount_kobo
                            ),
                            else_=-LedgerEntry.amount_kobo
                        )
                    ),
                    0
                )
            ).where(
                LedgerEntry.ledger_account_id == collection_account.id
            )
        )

        available = max(balance_result.scalar_one(), 0)

    rules_result = await db.execute(
        select(SplitRule)
        .where(
            SplitRule.user_id == user_id,
            SplitRule.is_active.is_(True)
        )
        .order_by(
            SplitRule.priority.asc(),
            SplitRule.created_at.asc()
        )
    )

    rules = list(rules_result.scalars().all())

    eligible_rules = []
    destinations = {}
    skipped_items = []

    for rule in rules:

        if rule.wallet_id is not None:
            result = await db.execute(
                select(Wallet).where(
                    Wallet.id == rule.wallet_id,
                    Wallet.user_id == user_id,
                    Wallet.is_active.is_(True)
                )
            )

            destination = result.scalar_one_or_none()
            destination_type = "wallet"

        else:
            result = await db.execute(
                select(Beneficiary).where(
                    Beneficiary.id == rule.beneficiary_id,
                    Beneficiary.user_id == user_id,
                    Beneficiary.is_active.is_(True)
                )
            )

            destination = result.scalar_one_or_none()
            destination_type = "beneficiary"

        if destination is None:
            skipped_items.append({
                "rule_id": rule.id,
                "destination_id": (
                    rule.wallet_id
                    if rule.wallet_id is not None
                    else rule.beneficiary_id
                ),
                "destination_type": destination_type,
                "destination_name": "Inactive or unavailable destination",
                "allocation_type": rule.allocation_type,
                "amount_kobo": 0,
                "status": "skipped",
                "reason": "Destination is inactive or unavailable"
            })
            continue

        eligible_rules.append(rule)
        destinations[rule.id] = (
            destination,
            destination_type
        )

    allocations, remaining, allocation_skipped = calculate_allocations(
        available,
        eligible_rules
    )

    allocated_by_rule = {
        rule.id: amount
        for rule, amount in allocations
    }

    allocation_items = []

    for rule in eligible_rules:
        destination, destination_type = destinations[rule.id]
        amount = allocated_by_rule.get(rule.id)

        if amount is None:
            allocation_items.append({
                "rule_id": rule.id,
                "destination_id": destination.id,
                "destination_type": destination_type,
                "destination_name": (
                    destination.name
                    if destination_type == "wallet"
                    else destination.full_name
                ),
                "allocation_type": rule.allocation_type,
                "amount_kobo": 0,
                "status": "skipped",
                "reason": "Insufficient available balance or invalid allocation"
            })
        else:
            allocation_items.append({
                "rule_id": rule.id,
                "destination_id": destination.id,
                "destination_type": destination_type,
                "destination_name": (
                    destination.name
                    if destination_type == "wallet"
                    else destination.full_name
                ),
                "allocation_type": rule.allocation_type,
                "amount_kobo": amount,
                "status": "allocated",
                "reason": None
            })

    allocation_items.extend(skipped_items)

    total_allocated = sum(allocated_by_rule.values())

    return {
        "salary_account": salary_account,
        "collection_account": collection_account,
        "available_amount_kobo": available,
        "total_allocated_kobo": total_allocated,
        "remaining_amount_kobo": remaining,
        "has_skipped_allocations": (
            allocation_skipped or bool(skipped_items)
        ),
        "allocations": allocation_items,
        "calculated_allocations": allocations,
        "destinations": destinations
    }


async def preview_manual_split(
    db: AsyncSession,
    user_id: UUID
) -> dict:
    """Return only the client-facing fields from a manual split preview.

    Args:
        db: Database session used to build the preview.
        user_id: Owner whose balance and rules are evaluated.

    Returns:
        Available balance, allocation totals, skipped state, and allocations.

    Raises:
        ValueError: If the user's salary account is missing or inactive.
    """

    preview = await get_manual_split_preview(db, user_id)

    return {
        "available_amount_kobo": preview["available_amount_kobo"],
        "total_allocated_kobo": preview["total_allocated_kobo"],
        "remaining_amount_kobo": preview["remaining_amount_kobo"],
        "has_skipped_allocations": preview["has_skipped_allocations"],
        "allocations": preview["allocations"]
    }


async def execute_manual_split(
    db: AsyncSession,
    user_id: UUID,
    idempotency_key: UUID
) -> SplitExecution:
    """Create an idempotent manual split and its ledger/transfer records.

    Args:
        db: Database session used for the split transaction.
        user_id: Owner whose available salary balance is split.
        idempotency_key: Client-provided key used to prevent duplicate splits.

    Returns:
        The existing or newly persisted split execution.

    Raises:
        ValueError: If no balance is available, ledger setup is incomplete, or
            the transaction cannot safely be completed.
        Exception: Propagates unexpected database failures after rollback.
    """

    execution_key = f"manual:{idempotency_key}"

    existing_result = await db.execute(
        select(SplitExecution).where(
            SplitExecution.user_id == user_id,
            SplitExecution.idempotency_key == execution_key
        )
    )

    existing_execution = existing_result.scalar_one_or_none()

    if existing_execution:
        return existing_execution

    # Lock the balance source during calculation and persist all resulting
    # ledger entries and transfers atomically.
    try:
        preview = await get_manual_split_preview(
            db,
            user_id,
            lock=True
        )

        if preview["available_amount_kobo"] <= 0:
            raise ValueError("There is no available salary balance to split")

        execution = SplitExecution(
            user_id=user_id,
            salary_payment_id=None,
            execution_type="manual",
            status="pending",
            total_amount_kobo=0,
            has_skipped_allocations=False,
            idempotency_key=execution_key,
            started_at=datetime.now(timezone.utc)
        )

        db.add(execution)
        await db.flush()

        collection_account = preview["collection_account"]

        if collection_account is None:
            raise ValueError("Salary collection ledger account not found")

        beneficiary_allocations = [
            (rule, amount)
            for rule, amount in preview["calculated_allocations"]
            if rule.beneficiary_id is not None
        ]

        beneficiary_payable = None

        if beneficiary_allocations:
            beneficiary_payable = await get_or_create_ledger_account(
                db,
                user_id,
                "beneficiary_payable"
            )

        allocated = 0
        pending_transfers = 0

        for rule, amount in preview["calculated_allocations"]:

            destination, destination_type = preview["destinations"][rule.id]

            reference = f"split:{execution.id}:rule:{rule.id}"

            if destination_type == "wallet":

                wallet_ledger_result = await db.execute(
                    select(LedgerAccount).where(
                        LedgerAccount.wallet_id == destination.id,
                        LedgerAccount.user_id == user_id
                    )
                )

                wallet_ledger = wallet_ledger_result.scalar_one_or_none()

                if wallet_ledger is None:
                    raise ValueError(
                        f"Ledger account missing for wallet {destination.name}"
                    )

                db.add_all([
                    LedgerEntry(
                        ledger_account_id=collection_account.id,
                        execution_id=execution.id,
                        transaction_reference=reference,
                        entry_type="debit",
                        amount_kobo=amount,
                        currency="NGN"
                    ),
                    LedgerEntry(
                        ledger_account_id=wallet_ledger.id,
                        execution_id=execution.id,
                        transaction_reference=reference,
                        entry_type="credit",
                        amount_kobo=amount,
                        currency="NGN"
                    )
                ])

            else:

                db.add_all([
                    LedgerEntry(
                        ledger_account_id=collection_account.id,
                        execution_id=execution.id,
                        transaction_reference=reference,
                        entry_type="debit",
                        amount_kobo=amount,
                        currency="NGN"
                    ),
                    LedgerEntry(
                        ledger_account_id=beneficiary_payable.id,
                        execution_id=execution.id,
                        transaction_reference=reference,
                        entry_type="credit",
                        amount_kobo=amount,
                        currency="NGN"
                    )
                ])

                db.add(
                    Transfer(
                        execution_id=execution.id,
                        split_rule_id=rule.id,
                        beneficiary_id=destination.id,
                        idempotency_key=reference,
                        amount_kobo=amount,
                        currency="NGN",
                        status="pending"
                    )
                )

                pending_transfers += 1

            allocated += amount

        execution.total_amount_kobo = allocated
        execution.has_skipped_allocations = preview[
            "has_skipped_allocations"
        ]

        if pending_transfers:
            execution.status = "pending"
        elif execution.has_skipped_allocations:
            execution.status = "partially_completed"
        else:
            execution.status = "completed"

        if not pending_transfers:
            execution.completed_at = datetime.now(timezone.utc)

        await db.commit()
        await db.refresh(execution)

        return execution

    except IntegrityError:
        await db.rollback()

        existing_result = await db.execute(
            select(SplitExecution).where(
                SplitExecution.user_id == user_id,
                SplitExecution.idempotency_key == execution_key
            )
        )

        existing_execution = existing_result.scalar_one_or_none()

        if existing_execution:
            return existing_execution

        raise ValueError("Could not safely complete manual split")

    except Exception:
        await db.rollback()
        raise


async def get_user_split_executions(
    db: AsyncSession,
    user_id: UUID
) -> list[SplitExecution]:
    """List a user's split executions from newest to oldest.

    Args:
        db: Database session used for the query.
        user_id: Owner whose executions are requested.

    Returns:
        The user's split execution records in descending creation order.
    """

    result = await db.execute(
        select(SplitExecution)
        .where(SplitExecution.user_id == user_id)
        .order_by(SplitExecution.created_at.desc())
    )

    return list(result.scalars().all())


async def get_split_execution(
    db: AsyncSession,
    execution_id: UUID,
    user_id: UUID
) -> SplitExecution | None:
    """Find a split execution while enforcing user ownership.

    Args:
        db: Database session used for the query.
        execution_id: Execution identifier to retrieve.
        user_id: Required execution owner.

    Returns:
        The matching execution, or ``None`` if absent or not owned by the user.
    """

    result = await db.execute(
        select(SplitExecution).where(
            SplitExecution.id == execution_id,
            SplitExecution.user_id == user_id
        )
    )

    return result.scalar_one_or_none()

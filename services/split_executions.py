
"""Ledger account setup and automatic salary split execution."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from models import (
    Beneficiary,
    LedgerAccount,
    LedgerEntry,
    SalaryAccount,
    SalaryPayment,
    SplitExecution,
    SplitRule,
    Transfer,
    Wallet
)
from services.allocation import calculate_allocations


async def get_or_create_ledger_account(
    db: AsyncSession,
    user_id: UUID,
    account_type: str
) -> LedgerAccount:
    """Find a user's non-wallet ledger account or add it to the session.

    Args:
        db: Database session used for the lookup and potential insert.
        user_id: Ledger account owner.
        account_type: Account type to locate or create.

    Returns:
        The existing or newly added ledger account.
    """
    result = await db.execute(
        select(LedgerAccount).where(
            LedgerAccount.user_id == user_id,
            LedgerAccount.account_type == account_type,
            LedgerAccount.wallet_id.is_(None)
        )
    )

    account = result.scalar_one_or_none()

    if account is None:
        account = LedgerAccount(
            user_id=user_id,
            account_type=account_type,
            currency="NGN"
        )
        db.add(account)
        await db.flush()

    return account


async def execute_salary_split(
    db: AsyncSession,
    salary_payment_id: UUID
) -> SplitExecution:
    """Post salary collection and allocation entries for one payment.

    The operation is idempotent per salary payment and creates beneficiary
    transfers for allocations that require disbursement.

    Args:
        db: Database session used for the execution.
        salary_payment_id: Confirmed payment to allocate.

    Returns:
        The existing or newly created split execution.

    Raises:
        ValueError: If the payment is missing or unconfirmed, its salary account
            is unavailable, or required ledger data is missing.
        Exception: Propagates database failures after transaction rollback.
    """

    payment_result = await db.execute(
        select(SalaryPayment)
        .where(SalaryPayment.id == salary_payment_id)
        .with_for_update()
    )

    payment = payment_result.scalar_one_or_none()

    if payment is None:
        raise ValueError("Salary payment not found")

    if payment.status != "confirmed":
        raise ValueError("Salary payment is not confirmed")

    payment_id = payment.id

    existing_result = await db.execute(
        select(SplitExecution).where(
            SplitExecution.salary_payment_id == payment_id
        )
    )

    existing_execution = existing_result.scalar_one_or_none()

    if existing_execution:
        return existing_execution

    salary_account_result = await db.execute(
        select(SalaryAccount)
        .where(SalaryAccount.id == payment.salary_account_id)
        .with_for_update()
    )

    salary_account = salary_account_result.scalar_one_or_none()

    if salary_account is None:
        raise ValueError("Salary account not found")

    if not salary_account.is_active:
        raise ValueError("Salary account is inactive")

    execution = SplitExecution(
        user_id=payment.user_id,
        salary_payment_id=payment_id,
        execution_type="automatic",
        status="pending",
        total_amount_kobo=0,
        idempotency_key=f"salary-payment:{payment_id}",
        started_at=datetime.now(timezone.utc)
    )

    db.add(execution)
    await db.flush()

    collection_account = await get_or_create_ledger_account(
        db,
        payment.user_id,
        "salary_collection"
    )

    clearing_account = await get_or_create_ledger_account(
        db,
        payment.user_id,
        "provider_clearing"
    )

    # Record the movement from provider clearing into the user's collection
    # account before applying any individual split allocations.
    db.add_all([
        LedgerEntry(
            ledger_account_id=clearing_account.id,
            execution_id=execution.id,
            transaction_reference=f"salary:{payment.provider_reference}",
            entry_type="debit",
            amount_kobo=payment.amount_kobo,
            currency="NGN"
        ),
        LedgerEntry(
            ledger_account_id=collection_account.id,
            execution_id=execution.id,
            transaction_reference=f"salary:{payment.provider_reference}",
            entry_type="credit",
            amount_kobo=payment.amount_kobo,
            currency="NGN"
        )
    ])

    rules_result = await db.execute(
        select(SplitRule)
        .where(
            SplitRule.user_id == payment.user_id,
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
    skipped = False

    for rule in rules:
        if rule.wallet_id is not None:
            result = await db.execute(
                select(Wallet).where(
                    Wallet.id == rule.wallet_id,
                    Wallet.user_id == payment.user_id,
                    Wallet.is_active.is_(True)
                )
            )

            destination = result.scalar_one_or_none()

        elif rule.beneficiary_id is not None:
            result = await db.execute(
                select(Beneficiary).where(
                    Beneficiary.id == rule.beneficiary_id,
                    Beneficiary.user_id == payment.user_id,
                    Beneficiary.is_active.is_(True)
                )
            )

            destination = result.scalar_one_or_none()

        else:
            destination = None

        if destination is None:
            skipped = True
            continue

        eligible_rules.append(rule)
        destinations[rule.id] = destination

    allocations, _, allocation_skipped = calculate_allocations(
        payment.amount_kobo,
        eligible_rules
    )

    skipped = skipped or allocation_skipped

    beneficiary_allocations = [
        (rule, amount)
        for rule, amount in allocations
        if rule.beneficiary_id is not None
    ]

    beneficiary_payable = None

    if beneficiary_allocations:
        beneficiary_payable = await get_or_create_ledger_account(
            db,
            payment.user_id,
            "beneficiary_payable"
        )

    allocated = 0
    pending_transfers = 0

    for rule, amount in allocations:
        destination = destinations[rule.id]

        reference = f"split:{execution.id}:rule:{rule.id}"

        if rule.wallet_id is not None:
            wallet_ledger_result = await db.execute(
                select(LedgerAccount).where(
                    LedgerAccount.wallet_id == destination.id
                )
            )

            wallet_ledger = wallet_ledger_result.scalar_one_or_none()

            if wallet_ledger is None:
                raise ValueError("Wallet ledger account is missing")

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
    execution.has_skipped_allocations = skipped

    if pending_transfers:
        execution.status = "pending"
    elif skipped:
        execution.status = "partially_completed"
    else:
        execution.status = "completed"

    if not pending_transfers:
        execution.completed_at = datetime.now(timezone.utc)

    try:
        await db.commit()
        await db.refresh(execution)

    except IntegrityError:
        await db.rollback()

        result = await db.execute(
            select(SplitExecution).where(
                SplitExecution.salary_payment_id == payment_id
            )
        )

        existing_execution = result.scalar_one_or_none()

        if existing_execution:
            return existing_execution

        raise ValueError("Could not safely complete salary split")

    except Exception:
        await db.rollback()
        raise

    return execution

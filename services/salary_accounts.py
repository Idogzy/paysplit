"""Creation and retrieval operations for reserved salary accounts."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from models import SalaryAccount, User
from services.monnify import (
    MonnifyError,
    create_reserved_account
)


async def create_salary_account(
    db: AsyncSession,
    user: User,
    bvn: str
) -> SalaryAccount:
    """Create a provider salary account for an eligible user.

    Args:
        db: Database session used to persist the account.
        user: Owner requesting the account.
        bvn: Verified user's Bank Verification Number.

    Returns:
        The existing or newly created salary account.

    Raises:
        ValueError: If required identity checks fail or the account cannot be
            saved.
        MonnifyError: If the provider cannot create a reserved account.
    """

    if user.bvn_status != "verified":
        raise ValueError("BVN verification is required")

    if user.liveness_status != "verified":
        raise ValueError("Liveness verification is required")

    result = await db.execute(
        select(SalaryAccount).where(
            SalaryAccount.user_id == user.id
        )
    )

    existing_account = result.scalar_one_or_none()

    if existing_account:
        return existing_account

    account_reference = f"paysplit-{user.id}"

    provider_account = await create_reserved_account(
        account_reference=account_reference,
        account_name=user.full_name,
        customer_email=user.email,
        customer_name=user.full_name,
        bvn=bvn
    )

    bank_account = provider_account.accounts[0]

    salary_account = SalaryAccount(
        user_id=user.id,
        provider="monnify",
        provider_account_id=provider_account.reservationReference,
        account_number=bank_account.accountNumber,
        account_name=bank_account.accountName,
        bank_name=bank_account.bankName,
        currency=provider_account.currencyCode
    )

    db.add(salary_account)

    try:
        await db.commit()
        await db.refresh(salary_account)

    except IntegrityError:
        await db.rollback()

        result = await db.execute(
            select(SalaryAccount).where(
                SalaryAccount.user_id == user.id
            )
        )

        existing_account = result.scalar_one_or_none()

        if existing_account:
            return existing_account

        raise ValueError("Could not save the salary account")

    except Exception:
        await db.rollback()
        raise

    return salary_account


async def get_salary_account(
    db: AsyncSession,
    user_id: UUID
) -> SalaryAccount | None:
    """Retrieve a user's salary account, if one has been created.

    Args:
        db: Database session used for the query.
        user_id: Owner of the salary account.

    Returns:
        The matching account, or ``None`` if the user has none.
    """

    result = await db.execute(
        select(SalaryAccount).where(
            SalaryAccount.user_id == user_id
        )
    )

    return result.scalar_one_or_none()
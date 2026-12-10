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

    result = await db.execute(
        select(SalaryAccount).where(
            SalaryAccount.user_id == user_id
        )
    )

    return result.scalar_one_or_none()
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Beneficiary


async def create_beneficiary(
    db: AsyncSession,
    user_id: UUID,
    full_name: str,
    bank_name: str,
    bank_code: str,
    account_number: str
) -> Beneficiary:
    beneficiary = Beneficiary(
        user_id=user_id,
        full_name=full_name,
        bank_name=bank_name,
        bank_code=bank_code,
        account_number=account_number
    )

    db.add(beneficiary)

    try:
        await db.commit()
        await db.refresh(beneficiary)
    except Exception:
        await db.rollback()
        raise

    return beneficiary


async def get_user_beneficiaries(
    db: AsyncSession,
    user_id: UUID
) -> list[Beneficiary]:
    result = await db.execute(
        select(Beneficiary)
        .where(Beneficiary.user_id == user_id)
        .order_by(Beneficiary.created_at.desc())
    )

    return list(result.scalars().all())


async def get_beneficiary(
    db: AsyncSession,
    beneficiary_id: UUID,
    user_id: UUID
) -> Beneficiary | None:
    result = await db.execute(
        select(Beneficiary).where(
            Beneficiary.id == beneficiary_id,
            Beneficiary.user_id == user_id
        )
    )

    return result.scalar_one_or_none()


async def update_beneficiary(
    db: AsyncSession,
    beneficiary_id: UUID,
    user_id: UUID,
    is_active: bool
) -> Beneficiary | None:
    beneficiary = await get_beneficiary(
        db,
        beneficiary_id,
        user_id
    )

    if beneficiary is None:
        return None

    beneficiary.is_active = is_active

    try:
        await db.commit()
        await db.refresh(beneficiary)
    except Exception:
        await db.rollback()
        raise

    return beneficiary
"""Database operations for user-owned bank beneficiaries."""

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
    """Create and persist a beneficiary for a user.

    Args:
        db: Database session used for the write.
        user_id: Owner of the new beneficiary.
        full_name: Beneficiary account holder's name.
        bank_name: Display name of the destination bank.
        bank_code: Provider bank identifier.
        account_number: Destination account number.

    Returns:
        The persisted beneficiary.

    Raises:
        Exception: Propagates database errors after rolling back the session.
    """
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
    """Return a user's beneficiaries, newest first.

    Args:
        db: Database session used for the query.
        user_id: Owner whose beneficiaries are requested.

    Returns:
        The matching beneficiaries ordered by creation time descending.
    """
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
    """Find a beneficiary by ID while enforcing user ownership.

    Args:
        db: Database session used for the query.
        beneficiary_id: Beneficiary identifier to find.
        user_id: Required beneficiary owner.

    Returns:
        The matching beneficiary, or ``None`` if it is absent or not owned by
        the user.
    """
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
    """Change a user's beneficiary activation state.

    Args:
        db: Database session used for the update.
        beneficiary_id: Beneficiary identifier to update.
        user_id: Required beneficiary owner.
        is_active: New activation state.

    Returns:
        The updated beneficiary, or ``None`` if it is absent or not owned by
        the user.

    Raises:
        Exception: Propagates database errors after rolling back the session.
    """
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
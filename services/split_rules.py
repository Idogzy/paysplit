"""Validation and persistence operations for user split rules."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from models import Beneficiary, SplitRule, Wallet


async def validate_destination(
    db: AsyncSession,
    user_id: UUID,
    wallet_id: UUID | None,
    beneficiary_id: UUID | None
) -> bool:
    """Check that the chosen destination is active and belongs to the user.

    Args:
        db: Database session used for the lookup.
        user_id: Required destination owner.
        wallet_id: Optional wallet destination identifier.
        beneficiary_id: Optional beneficiary destination identifier.

    Returns:
        Whether the selected destination exists, is active, and is user-owned.
    """
    if wallet_id is not None:
        result = await db.execute(
            select(Wallet).where(
                Wallet.id == wallet_id,
                Wallet.user_id == user_id,
                Wallet.is_active.is_(True)
            )
        )
    else:
        result = await db.execute(
            select(Beneficiary).where(
                Beneficiary.id == beneficiary_id,
                Beneficiary.user_id == user_id,
                Beneficiary.is_active.is_(True)
            )
        )

    return result.scalar_one_or_none() is not None


async def create_split_rule(
    db: AsyncSession,
    user_id: UUID,
    wallet_id: UUID | None,
    beneficiary_id: UUID | None,
    allocation_type: str,
    fixed_amount_kobo: int | None,
    percentage_basis_points: int | None,
    priority: int
) -> SplitRule:
    """Validate and persist a user's allocation rule.

    Args:
        db: Database session used for the write.
        user_id: Rule owner.
        wallet_id: Optional wallet destination.
        beneficiary_id: Optional beneficiary destination.
        allocation_type: ``"fixed"`` or ``"percentage"``.
        fixed_amount_kobo: Fixed allocation amount when applicable.
        percentage_basis_points: Percentage in basis points when applicable.
        priority: Ordering priority for applying the rule.

    Returns:
        The persisted split rule.

    Raises:
        ValueError: If the destination is invalid or an active rule already
            exists for it.
    """
    valid_destination = await validate_destination(
        db, user_id, wallet_id, beneficiary_id
    )

    if not valid_destination:
        raise ValueError("Destination not found or inactive")

    rule = SplitRule(
        user_id=user_id,
        wallet_id=wallet_id,
        beneficiary_id=beneficiary_id,
        allocation_type=allocation_type,
        fixed_amount_kobo=fixed_amount_kobo,
        percentage_basis_points=percentage_basis_points,
        priority=priority
    )

    db.add(rule)

    try:
        await db.commit()
        await db.refresh(rule)
    except IntegrityError:
        await db.rollback()
        raise ValueError("An active rule already exists for this destination")
    except Exception:
        await db.rollback()
        raise

    return rule


async def get_user_split_rules(
    db: AsyncSession,
    user_id: UUID
) -> list[SplitRule]:
    """List a user's split rules in priority and creation order.

    Args:
        db: Database session used for the query.
        user_id: Owner whose split rules are requested.

    Returns:
        The user's split rule records.
    """
    result = await db.execute(
        select(SplitRule)
        .where(SplitRule.user_id == user_id)
        .order_by(SplitRule.priority.asc(), SplitRule.created_at.asc())
    )

    return list(result.scalars().all())


async def get_split_rule(
    db: AsyncSession,
    rule_id: UUID,
    user_id: UUID
) -> SplitRule | None:
    """Find a split rule while enforcing user ownership.

    Args:
        db: Database session used for the query.
        rule_id: Rule identifier to retrieve.
        user_id: Required rule owner.

    Returns:
        The matching rule, or ``None`` if absent or not owned by the user.
    """
    result = await db.execute(
        select(SplitRule).where(
            SplitRule.id == rule_id,
            SplitRule.user_id == user_id
        )
    )

    return result.scalar_one_or_none()


async def update_split_rule(
    db: AsyncSession,
    rule_id: UUID,
    user_id: UUID,
    priority: int | None = None,
    is_active: bool | None = None
) -> SplitRule | None:
    """Update a user's rule priority or activation state.

    Args:
        db: Database session used for the update.
        rule_id: Rule identifier to update.
        user_id: Required rule owner.
        priority: New priority, or ``None`` to leave it unchanged.
        is_active: New activation state, or ``None`` to leave it unchanged.

    Returns:
        The updated rule, or ``None`` if absent or not owned by the user.

    Raises:
        ValueError: If the destination is inactive or the update conflicts
            with active destination uniqueness.
    """
    rule = await get_split_rule(db, rule_id, user_id)

    if rule is None:
        return None

    if priority is not None:
        rule.priority = priority

    if is_active is not None:
        if is_active and not await validate_destination(
            db, user_id, rule.wallet_id, rule.beneficiary_id
        ):
            raise ValueError("Cannot activate a rule with an inactive destination")

        rule.is_active = is_active

    try:
        await db.commit()
        await db.refresh(rule)
    except IntegrityError:
        await db.rollback()
        raise ValueError("An active rule already exists for this destination")
    except Exception:
        await db.rollback()
        raise

    return rule
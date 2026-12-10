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
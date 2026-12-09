from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import LedgerAccount, Wallet


async def create_wallet(
    db: AsyncSession,
    user_id: UUID,
    name: str,
    currency: str
) -> Wallet:
    wallet = Wallet(
        user_id=user_id,
        name=name,
        currency=currency
    )

    db.add(wallet)

    try:
        await db.flush()

        ledger_account = LedgerAccount(
            user_id=user_id,
            wallet_id=wallet.id,
            account_type="savings_wallet",
            currency=currency
        )

        db.add(ledger_account)

        await db.commit()
        await db.refresh(wallet)

    except Exception:
        await db.rollback()
        raise

    return wallet


async def get_user_wallets(
    db: AsyncSession,
    user_id: UUID
) -> list[Wallet]:
    result = await db.execute(
        select(Wallet)
        .where(Wallet.user_id == user_id)
        .order_by(Wallet.created_at.desc())
    )

    return list(result.scalars().all())


async def update_wallet(
    db: AsyncSession,
    wallet_id: UUID,
    user_id: UUID,
    name: str | None = None,
    is_active: bool | None = None
) -> Wallet | None:
    result = await db.execute(
        select(Wallet).where(
            Wallet.id == wallet_id,
            Wallet.user_id == user_id
        )
    )

    wallet = result.scalar_one_or_none()

    if wallet is None:
        return None

    if name is not None:
        wallet.name = name

    if is_active is not None:
        wallet.is_active = is_active

    await db.commit()
    await db.refresh(wallet)

    return wallet


async def get_wallet(
    db: AsyncSession,
    wallet_id: UUID,
    user_id: UUID
) -> Wallet | None:
    result = await db.execute(
        select(Wallet).where(
            Wallet.id == wallet_id,
            Wallet.user_id == user_id
        )
    )

    return result.scalar_one_or_none()
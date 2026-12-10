from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models import LedgerAccount, LedgerEntry, Wallet


def wallet_balance_expression():
    return (
        select(
            func.coalesce(
                func.sum(
                    case(
                        (LedgerEntry.entry_type == "credit", LedgerEntry.amount_kobo),
                        (LedgerEntry.entry_type == "debit", -LedgerEntry.amount_kobo),
                        else_=0
                    )
                ),
                0
            )
        )
        .select_from(LedgerEntry)
        .join(
            LedgerAccount,
            LedgerEntry.ledger_account_id == LedgerAccount.id
        )
        .where(
            LedgerAccount.wallet_id == Wallet.id,
            LedgerAccount.account_type == "savings_wallet"
        )
        .correlate(Wallet)
        .scalar_subquery()
    )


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

        result = await db.execute(
            select(Wallet, wallet_balance_expression()).where(
                Wallet.id == wallet.id
            )
        )

        wallet, balance = result.one()
        wallet.balance_kobo = int(balance or 0)

    except Exception:
        await db.rollback()
        raise

    return wallet


async def get_user_wallets(
    db: AsyncSession,
    user_id: UUID
) -> list[Wallet]:
    result = await db.execute(
        select(
            Wallet,
            wallet_balance_expression()
        )
        .where(Wallet.user_id == user_id)
        .order_by(Wallet.created_at.desc())
    )

    wallets = []

    for wallet, balance in result.all():
        wallet.balance_kobo = int(balance or 0)
        wallets.append(wallet)

    return wallets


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

    result = await db.execute(
        select(Wallet, wallet_balance_expression()).where(
            Wallet.id == wallet_id
        )
    )

    wallet, balance = result.one()
    wallet.balance_kobo = int(balance or 0)

    return wallet


async def get_wallet(
    db: AsyncSession,
    wallet_id: UUID,
    user_id: UUID
) -> Wallet | None:
    result = await db.execute(
        select(
            Wallet,
            wallet_balance_expression()
        ).where(
            Wallet.id == wallet_id,
            Wallet.user_id == user_id
        )
    )

    row = result.one_or_none()

    if row is None:
        return None

    wallet, balance = row
    wallet.balance_kobo = int(balance or 0)

    return wallet
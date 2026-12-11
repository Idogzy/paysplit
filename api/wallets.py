"""HTTP endpoints for creating, listing, and updating wallets."""

from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from core.dependencies import get_db
from core.user_dependencies import get_current_user_profile
from models import User
from schemas.wallet import WalletCreate, WalletResponse, WalletUpdate
from services.wallets import (
    create_wallet,
    get_user_wallets,
    get_wallet,
    update_wallet
)


router = APIRouter(prefix="/wallets", tags=["Wallets"])


@router.post(
    "",
    response_model=WalletResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_wallet_endpoint(
    data: WalletCreate,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """Create a wallet for the authenticated user.

    Args:
        data: Validated wallet name and currency.
        current_user: Authenticated application profile.
        db: Database session used to create the wallet and ledger account.

    Returns:
        The created wallet response.
    """
    return await create_wallet(
        db,
        current_user.id,
        data.name,
        data.currency
    )


@router.get("", response_model=list[WalletResponse])
async def list_wallets(
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """List the authenticated user's wallets with their balances.

    Args:
        current_user: Authenticated application profile.
        db: Database session used for the query.

    Returns:
        The user's wallet responses.
    """
    return await get_user_wallets(db, current_user.id)


@router.patch("/{wallet_id}", response_model=WalletResponse)
async def edit_wallet(
    wallet_id: UUID,
    data: WalletUpdate,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """Update an authenticated user's wallet fields.

    Args:
        wallet_id: Identifier of the wallet to update.
        data: Optional name and activation state.
        current_user: Authenticated application profile.
        db: Database session used for the update.

    Returns:
        The updated wallet response.

    Raises:
        HTTPException: If the wallet is absent or not owned by the user.
    """
    wallet = await update_wallet(
        db,
        wallet_id,
        current_user.id,
        data.name,
        data.is_active
    )

    if wallet is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wallet not found"
        )

    return wallet


@router.get("/{wallet_id}", response_model=WalletResponse)
async def retrieve_wallet(
    wallet_id: UUID,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve one wallet and its balance for the authenticated user.

    Args:
        wallet_id: Identifier of the wallet to retrieve.
        current_user: Authenticated application profile.
        db: Database session used for the query.

    Returns:
        The matching wallet response.

    Raises:
        HTTPException: If the wallet is absent or not owned by the user.
    """
    wallet = await get_wallet(db, wallet_id, current_user.id)

    if wallet is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wallet not found"
        )

    return wallet
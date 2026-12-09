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
    return await get_user_wallets(db, current_user.id)


@router.patch("/{wallet_id}", response_model=WalletResponse)
async def edit_wallet(
    wallet_id: UUID,
    data: WalletUpdate,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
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
    wallet = await get_wallet(db, wallet_id, current_user.id)

    if wallet is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Wallet not found"
        )

    return wallet
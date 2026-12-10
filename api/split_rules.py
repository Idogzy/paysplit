
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from core.user_dependencies import get_current_user_profile
from models import User
from schemas.split_rule import (
    SplitRuleCreate,
    SplitRuleResponse,
    SplitRuleUpdate
)
from services.split_rules import (
    create_split_rule,
    get_user_split_rules,
    get_split_rule,
    update_split_rule
)


router = APIRouter(prefix="/split-rules", tags=["Split Rules"])


@router.post(
    "",
    response_model=SplitRuleResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_split_rule_endpoint(
    data: SplitRuleCreate,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await create_split_rule(
            db,
            current_user.id,
            data.wallet_id,
            data.beneficiary_id,
            data.allocation_type,
            data.fixed_amount_kobo,
            data.percentage_basis_points,
            data.priority
        )
    except ValueError as error:
        message = str(error)
        code = (
            status.HTTP_409_CONFLICT
            if "already exists" in message
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=message)


@router.get("", response_model=list[SplitRuleResponse])
async def list_split_rules(
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    return await get_user_split_rules(db, current_user.id)


@router.get("/{rule_id}", response_model=SplitRuleResponse)
async def retrieve_split_rule(
    rule_id: UUID,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    rule = await get_split_rule(db, rule_id, current_user.id)

    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Split rule not found"
        )

    return rule


@router.patch("/{rule_id}", response_model=SplitRuleResponse)
async def edit_split_rule(
    rule_id: UUID,
    data: SplitRuleUpdate,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    try:
        rule = await update_split_rule(
            db,
            rule_id,
            current_user.id,
            data.priority,
            data.is_active
        )
    except ValueError as error:
        message = str(error)
        code = (
            status.HTTP_409_CONFLICT
            if "already exists" in message
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=message)

    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Split rule not found"
        )

    return rule

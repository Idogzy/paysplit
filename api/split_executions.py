
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from core.user_dependencies import get_current_user_profile
from models import User
from schemas.split_execution import (
    ManualSplitExecuteRequest,
    ManualSplitPreviewResponse,
    SplitExecutionListResponse,
    SplitExecutionResponse
)
from services.manual_split_executions import (
    execute_manual_split,
    get_split_execution,
    get_user_split_executions,
    preview_manual_split
)


router = APIRouter(
    prefix="/split-executions",
    tags=["Split Executions"]
)


@router.get(
    "/preview",
    response_model=ManualSplitPreviewResponse
)
async def preview_manual_split_endpoint(
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await preview_manual_split(db, current_user.id)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )


@router.post(
    "/manual",
    response_model=SplitExecutionResponse,
    status_code=status.HTTP_201_CREATED
)
async def execute_manual_split_endpoint(
    data: ManualSplitExecuteRequest,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    try:
        return await execute_manual_split(
            db,
            current_user.id,
            data.idempotency_key
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )


@router.get(
    "",
    response_model=SplitExecutionListResponse
)
async def list_split_executions(
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    executions = await get_user_split_executions(
        db,
        current_user.id
    )

    return {"executions": executions}


@router.get(
    "/{execution_id}",
    response_model=SplitExecutionResponse
)
async def retrieve_split_execution(
    execution_id: UUID,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    execution = await get_split_execution(
        db,
        execution_id,
        current_user.id
    )

    if execution is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Split execution not found"
        )

    return execution

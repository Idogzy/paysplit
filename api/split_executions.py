
"""HTTP endpoints for previewing and retrieving split executions."""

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
    """Preview allocations against the current salary collection balance.

    Args:
        current_user: Authenticated application profile.
        db: Database session used for the preview.

    Returns:
        A preview of available funds and proposed allocations.

    Raises:
        HTTPException: If the salary account is missing or inactive.
    """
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
    """Execute a manual split using the supplied idempotency key.

    Args:
        data: Request containing the client idempotency key.
        current_user: Authenticated application profile.
        db: Database session used for the split.

    Returns:
        The resulting split execution response.

    Raises:
        HTTPException: If no funds can be split or the split cannot be
            completed safely.
    """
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
    """List split executions owned by the authenticated user.

    Args:
        current_user: Authenticated application profile.
        db: Database session used for the query.

    Returns:
        A response containing the user's split executions.
    """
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
    """Retrieve one split execution belonging to the current user.

    Args:
        execution_id: Identifier of the split execution.
        current_user: Authenticated application profile.
        db: Database session used for the query.

    Returns:
        The matching split execution response.

    Raises:
        HTTPException: If the execution is absent or not user-owned.
    """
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

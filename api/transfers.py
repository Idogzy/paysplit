"""HTTP endpoints for account validation and beneficiary transfers."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from core.user_dependencies import get_current_user_profile
from models import Beneficiary, SplitExecution, Transfer
from services.monnify import (
    MonnifyError,
    authorize_single_transfer,
    get_single_transfer_status,
    initiate_single_transfer,
    validate_bank_account
)


router = APIRouter(
    prefix="/transfers",
    tags=["Transfers"]
)


class BankAccountValidationRequest(BaseModel):
    """Validated bank account details for provider name resolution."""

    account_number: str = Field(pattern=r"^\d{10}$")
    bank_code: str = Field(min_length=1, max_length=20)


class TransferAuthorizationRequest(BaseModel):
    """Provider authorization code required to continue a pending transfer."""

    authorization_code: str = Field(min_length=4, max_length=20)


async def get_user_transfer(
    db: AsyncSession,
    transfer_id: UUID,
    user_id: UUID,
    lock: bool = False
):
    """Find a transfer through its owning split execution.

    Args:
        db: Database session used for the query.
        transfer_id: Transfer identifier to retrieve.
        user_id: Required owner of the associated execution.
        lock: Whether to acquire a row lock for subsequent updates.

    Returns:
        The matching transfer, or ``None`` if absent or not user-owned.
    """
    query = (
        select(Transfer)
        .join(
            SplitExecution,
            Transfer.execution_id == SplitExecution.id
        )
        .where(
            Transfer.id == transfer_id,
            SplitExecution.user_id == user_id
        )
    )

    if lock:
        query = query.with_for_update(of=Transfer)

    result = await db.execute(query)

    return result.scalar_one_or_none()


def save_provider_reference(transfer: Transfer, result: dict) -> None:
    """Copy a provider transaction reference onto a transfer when present.

    Args:
        transfer: Transfer record to update.
        result: Provider response that may contain ``transactionReference``.
    """
    provider_reference = result.get("transactionReference")

    if provider_reference:
        transfer.provider_reference = provider_reference


@router.post("/validate-account")
async def validate_beneficiary_account(
    data: BankAccountValidationRequest,
    current_user=Depends(get_current_user_profile)
):
    """Resolve the submitted bank account with Monnify.

    Args:
        data: Validated account number and bank code.
        current_user: Authenticated user requesting the lookup.

    Returns:
        The provider's account validation details.

    Raises:
        HTTPException: If Monnify cannot validate the account.
    """
    try:
        return await validate_bank_account(
            data.account_number,
            data.bank_code
        )

    except MonnifyError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error)
        ) from error


@router.post("/{transfer_id}/initiate")
async def initiate_beneficiary_transfer(
    transfer_id: UUID,
    current_user=Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """Submit an eligible pending beneficiary transfer to Monnify.

    Args:
        transfer_id: Transfer record to initiate.
        current_user: Authenticated transfer owner.
        db: Database session used to load and update transfer state.

    Returns:
        Submission status, transfer references, and authorization requirement.

    Raises:
        HTTPException: If the transfer or beneficiary is unavailable, has
            already progressed, or Monnify cannot confirm the request.
    """
    transfer = await get_user_transfer(
        db,
        transfer_id,
        current_user.id,
        lock=True
    )

    if transfer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transfer not found"
        )

    if transfer.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Transfer has already been initiated or processed"
        )

    beneficiary_result = await db.execute(
        select(Beneficiary).where(
            Beneficiary.id == transfer.beneficiary_id,
            Beneficiary.user_id == current_user.id,
            Beneficiary.is_active.is_(True)
        )
    )

    beneficiary = beneficiary_result.scalar_one_or_none()

    if beneficiary is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Beneficiary is inactive or unavailable"
        )

    if not beneficiary.bank_code or not beneficiary.account_number:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Beneficiary bank details are incomplete"
        )

    try:
        account_details = await validate_bank_account(
            beneficiary.account_number,
            beneficiary.bank_code
        )

    except MonnifyError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error)
        ) from error

    account_name = (
        account_details.get("accountName")
        or account_details.get("account_name")
    )

    if not account_name:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Monnify did not return a verified account name"
        )

    transfer.status = "processing"
    await db.commit()

    try:
        result = await initiate_single_transfer(
            amount_kobo=transfer.amount_kobo,
            reference=transfer.idempotency_key,
            narration="PaySplit salary allocation",
            bank_code=beneficiary.bank_code,
            account_number=beneficiary.account_number,
            account_name=account_name
        )

        provider_status = str(result.get("status", "")).upper()

        transfer.status = (
            "pending_authorization"
            if provider_status == "PENDING_AUTHORIZATION"
            else "processing"
        )

        save_provider_reference(transfer, result)

        await db.commit()

        return {
            "message": "Transfer request submitted",
            "transfer_id": transfer.id,
            "reference": transfer.idempotency_key,
            "provider_status": provider_status,
            "status": transfer.status,
            "requires_authorization": (
                provider_status == "PENDING_AUTHORIZATION"
            )
        }

    except MonnifyError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "The transfer outcome may be uncertain. "
                "Check the transfer status before attempting anything again. "
                f"Provider message: {error}"
            )
        ) from error


@router.post("/{transfer_id}/authorize")
async def authorize_beneficiary_transfer(
    transfer_id: UUID,
    data: TransferAuthorizationRequest,
    current_user=Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """Submit an authorization code for a pending beneficiary transfer.

    Args:
        transfer_id: Transfer awaiting authorization.
        data: Validated provider authorization code.
        current_user: Authenticated transfer owner.
        db: Database session used to update transfer state.

    Returns:
        The authorization submission and resulting local/provider statuses.

    Raises:
        HTTPException: If the transfer is absent, not awaiting authorization,
            or Monnify cannot confirm the authorization request.
    """
    transfer = await get_user_transfer(
        db,
        transfer_id,
        current_user.id,
        lock=True
    )

    if transfer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transfer not found"
        )

    if transfer.status != "pending_authorization":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Transfer is not awaiting authorization"
        )

    transfer.status = "processing"
    await db.commit()

    try:
        result = await authorize_single_transfer(
            reference=transfer.idempotency_key,
            authorization_code=data.authorization_code
        )

        provider_status = str(result.get("status", "")).upper()

        transfer.status = (
            "pending_authorization"
            if provider_status == "PENDING_AUTHORIZATION"
            else "processing"
        )

        save_provider_reference(transfer, result)

        await db.commit()

        return {
            "message": "Transfer authorization submitted",
            "transfer_id": transfer.id,
            "provider_status": provider_status,
            "status": transfer.status
        }

    except MonnifyError as error:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "Authorization outcome may be uncertain. "
                "Check the transfer status before retrying. "
                f"Provider message: {error}"
            )
        ) from error


@router.get("/{transfer_id}/status")
async def reconcile_beneficiary_transfer(
    transfer_id: UUID,
    current_user=Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve provider status for an in-progress beneficiary transfer.

    Args:
        transfer_id: Transfer record to reconcile.
        current_user: Authenticated transfer owner.
        db: Database session used to read and update transfer state.

    Returns:
        The local and provider status details, or a message when reconciliation
        is unnecessary.

    Raises:
        HTTPException: If the transfer is absent or Monnify cannot return its
            current status.
    """
    transfer = await get_user_transfer(
        db,
        transfer_id,
        current_user.id
    )

    if transfer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transfer not found"
        )

    if transfer.status in {"pending", "failed", "success", "reversed"}:
        return {
            "transfer_id": transfer.id,
            "local_status": transfer.status,
            "provider_status": None,
            "message": "No provider reconciliation is required"
        }

    try:
        result = await get_single_transfer_status(
            transfer.idempotency_key
        )

    except MonnifyError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error)
        ) from error

    provider_status = str(result.get("status", "")).upper()

    save_provider_reference(transfer, result)

    if provider_status == "PENDING_AUTHORIZATION":
        transfer.status = "pending_authorization"

    await db.commit()

    return {
        "transfer_id": transfer.id,
        "reference": transfer.idempotency_key,
        "provider_reference": transfer.provider_reference,
        "local_status": transfer.status,
        "provider_status": provider_status,
        "transaction_description": result.get("transactionDescription"),
        "message": (
            "Final transfer settlement is handled by the Monnify webhook."
        )
    }

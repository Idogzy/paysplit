"""HTTP endpoints for BVN and liveness verification."""

import base64
import binascii

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from core.user_dependencies import get_current_user_profile
from models import User
from schemas.kyc import (
    BVNVerificationRequest,
    LivenessVerificationRequest,
    KYCResponse
)
from services.dojah import (
    DojahError,
    verify_bvn,
    verify_liveness
)

router = APIRouter(prefix="/kyc", tags=["KYC"])


@router.post("/bvn", response_model=KYCResponse)
async def verify_user_bvn(
    request: BVNVerificationRequest,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
) -> KYCResponse:
    """Verify the current user's BVN and persist the verification result.

    Args:
        request: BVN and identity details to verify.
        current_user: Authenticated application profile.
        db: Database session used to save KYC status.

    Returns:
        Current BVN and liveness status after verification.

    Raises:
        HTTPException: If verification is already complete, email is
            unverified, the provider fails, identity checks fail, or status
            persistence fails.
    """

    if current_user.bvn_status == "verified":
        raise HTTPException(status_code=409, detail="BVN already verified")

    if not current_user.email_verified:
        raise HTTPException(status_code=403, detail="Verify your email first")

    try:
        result = await verify_bvn(
            bvn=request.bvn,
            first_name=request.first_name.strip(),
            last_name=request.last_name.strip(),
            dob=request.date_of_birth.isoformat()
        )
    except DojahError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    checks_passed = all([
        result.first_name is not None and result.first_name.status,
        result.last_name is not None and result.last_name.status,
        result.date_of_birth is not None and result.date_of_birth.status
    ])

    if not checks_passed:
        current_user.bvn_status = "failed"
        current_user.kyc_status = "failed"
        response_status = "failed"
        message = "BVN verification failed."
    else:
        current_user.bvn_status = "verified"
        current_user.liveness_status = "not_started"
        current_user.kyc_status = "pending_liveness"
        response_status = "pending_liveness"
        message = "BVN verified. Liveness verification is required."

    try:
        await db.commit()
        await db.refresh(current_user)
    except Exception as error:
        await db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save KYC status"
        ) from error

    if response_status == "failed":
        raise HTTPException(status_code=400, detail=message)

    return KYCResponse(
        status=response_status,
        message=message,
        bvn_status=current_user.bvn_status,
        liveness_status=current_user.liveness_status
    )


@router.post("/liveness", response_model=KYCResponse)
async def verify_user_liveness(
    request: LivenessVerificationRequest,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
) -> KYCResponse:
    """Verify the current user's selfie and persist the liveness result.

    Args:
        request: Base64 image submitted for liveness verification.
        current_user: Authenticated application profile.
        db: Database session used to save KYC status.

    Returns:
        Current BVN and liveness status after verification.

    Raises:
        HTTPException: If prerequisite BVN verification is incomplete, image
            data is invalid, the provider response is unrecognized, or status
            persistence fails.
    """

    if current_user.bvn_status != "verified":
        raise HTTPException(
            status_code=403,
            detail="Complete BVN verification first"
        )

    if current_user.liveness_status == "verified":
        raise HTTPException(
            status_code=409,
            detail="Liveness has already been verified"
        )

    image = request.image

    if image.startswith("data:"):
        try:
            image = image.split(",", 1)[1]
        except IndexError:
            raise HTTPException(
                status_code=400,
                detail="Invalid image data"
            )

    try:
        base64.b64decode(image, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(
            status_code=400,
            detail="Image must be valid base64"
        )

    try:
        result = await verify_liveness(image)
    except DojahError as error:
        raise HTTPException(
            status_code=502,
            detail=str(error)
        ) from error

    entity = result.get("entity") if isinstance(result, dict) else None
    liveness = entity.get("liveness") if isinstance(entity, dict) else None
    liveness_check = (
        liveness.get("liveness_check")
        if isinstance(liveness, dict)
        else None
    )

    if liveness_check is not True and liveness_check is not False:
        raise HTTPException(
            status_code=502,
            detail="Dojah returned an unrecognized liveness response. KYC status was not changed."
        )

    if liveness_check is True:
        current_user.liveness_status = "verified"
        current_user.kyc_status = "verified"
        response_status = "verified"
        message = "Liveness verification successful. Your KYC is complete."
    else:
        current_user.liveness_status = "failed"
        current_user.kyc_status = "failed"
        response_status = "failed"
        message = "Liveness verification failed. Please try again."

    try:
        await db.commit()
        await db.refresh(current_user)
    except Exception as error:
        await db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save KYC status"
        ) from error

    if response_status == "failed":
        raise HTTPException(status_code=400, detail=message)

    return KYCResponse(
        status=response_status,
        message=message,
        bvn_status=current_user.bvn_status,
        liveness_status=current_user.liveness_status
    )

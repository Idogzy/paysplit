
"""Provider webhook routes with signature and payload validation."""

import json

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from services.monnify import (
    MONNIFY_BASE_URL,
    verify_webhook_signature
)
from services.salary_payments import process_salary_payment
from services.disbursement_events import process_disbursement_event


router = APIRouter(
    prefix="/webhooks",
    tags=["Webhooks"]
)


@router.post("/monnify")
async def monnify_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Validate and process a Monnify payment or disbursement event.

    Args:
        request: Incoming provider webhook request.
        db: Database session used to persist event and payment state.

    Returns:
        An acknowledgement containing the processed or ignored event status.

    Raises:
        HTTPException: If the signature, JSON payload, event data, or
            underlying event is invalid.
    """
    raw_body = await request.body()

    signature = request.headers.get("monnify-signature")

    # Verify the exact raw body before decoding it so the signature covers the
    # bytes supplied by the provider.
    if signature:
        if not verify_webhook_signature(raw_body, signature):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid webhook signature"
            )
    elif "sandbox" not in MONNIFY_BASE_URL.lower():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing webhook signature"
        )

    try:
        payload = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid webhook payload"
        )

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid webhook payload"
        )

    event_type = payload.get("eventType")
    event_data = payload.get("eventData")

    if not isinstance(event_data, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid event data"
        )

    try:
        if event_type == "SUCCESSFUL_TRANSACTION":

            product = event_data.get("product") or {}

            if product.get("type") != "RESERVED_ACCOUNT":
                return {
                    "status": "ignored",
                    "message": "Not a reserved account payment"
                }

            result = await process_salary_payment(
                db,
                event_data
            )

        elif event_type in {
            "SUCCESSFUL_DISBURSEMENT",
            "FAILED_DISBURSEMENT",
            "REVERSED_DISBURSEMENT"
        }:

            result = await process_disbursement_event(
                db,
                event_type,
                event_data
            )

        else:
            return {
                "status": "ignored",
                "message": "Event type is not processed"
            }

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        ) from error

    return {
        "status": result,
        "message": "Webhook processed"
    }

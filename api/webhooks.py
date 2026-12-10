import json

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from services.monnify import (
    MONNIFY_BASE_URL,
    verify_webhook_signature
)
from services.salary_payments import process_salary_payment


router = APIRouter(
    prefix="/webhooks",
    tags=["Webhooks"]
)


@router.post("/monnify")
async def monnify_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    raw_body = await request.body()

    signature = request.headers.get("monnify-signature")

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

    if event_type != "SUCCESSFUL_TRANSACTION":
        return {
            "status": "ignored",
            "message": "Event type is not processed"
        }

    if not isinstance(event_data, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid event data"
        )

    product = event_data.get("product") or {}

    if product.get("type") != "RESERVED_ACCOUNT":
        return {
            "status": "ignored",
            "message": "Not a reserved account payment"
        }

    try:
        result = await process_salary_payment(db, event_data)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        ) from error

    return {
        "status": result,
        "message": "Webhook processed"
    }
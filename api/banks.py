
"""HTTP endpoint for retrieving the Nigerian bank directory."""

from fastapi import APIRouter, HTTPException

from schemas.bank import BankResponse, BanksListResponse
from services.flutterwave import (
    FlutterwaveError,
    get_nigerian_banks
)


router = APIRouter(
    prefix="/banks",
    tags=["Banks"]
)


@router.get("/NG", response_model=BanksListResponse)
async def get_banks() -> BanksListResponse:
    """Return the Nigerian banks supported by the configured provider.

    Returns:
        A validated list of bank identifiers and names.

    Raises:
        HTTPException: If the upstream bank service cannot provide a result.
    """
    try:
        result = await get_nigerian_banks()

        return BanksListResponse(
            status=result.status,
            message=result.message,
            data=[
                BankResponse(
                    id=bank.id,
                    code=bank.code,
                    name=bank.name
                )
                for bank in result.data
            ]
        )

    except FlutterwaveError as error:
        raise HTTPException(
            status_code=502,
            detail=str(error)
        ) from error

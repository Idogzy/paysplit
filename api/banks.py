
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

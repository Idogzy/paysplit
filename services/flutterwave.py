
import os

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError


load_dotenv()

FLUTTERWAVE_SECRET_KEY = os.getenv("FLUTTERWAVE_SECRET_KEY")
FLUTTERWAVE_BASE_URL = "https://api.flutterwave.com/v3"


class FlutterwaveError(Exception):
    pass


class FlutterwaveBank(BaseModel):
    id: int
    code: str
    name: str


class FlutterwaveBanksResponse(BaseModel):
    status: str
    message: str
    data: list[FlutterwaveBank]


async def get_nigerian_banks() -> FlutterwaveBanksResponse:
    if not FLUTTERWAVE_SECRET_KEY:
        raise FlutterwaveError(
            "Flutterwave credentials are not configured"
        )

    url = f"{FLUTTERWAVE_BASE_URL}/banks/NG"

    headers = {
        "Authorization": f"Bearer {FLUTTERWAVE_SECRET_KEY}",
        "Content-Type": "application/json"
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()

    except httpx.HTTPStatusError as error:
        raise FlutterwaveError(
            f"Flutterwave request failed with status "
            f"{error.response.status_code}"
        ) from error

    except httpx.RequestError as error:
        raise FlutterwaveError(
            "Could not communicate with Flutterwave"
        ) from error

    try:
        result = FlutterwaveBanksResponse.model_validate(
            response.json()
        )

    except ValidationError as error:
        raise FlutterwaveError(
            "Invalid response received from Flutterwave"
        ) from error

    if result.status != "success":
        raise FlutterwaveError(result.message)

    return result

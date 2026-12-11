
"""Flutterwave client operations and bank-directory response models."""

import os

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError


load_dotenv()

FLUTTERWAVE_SECRET_KEY = os.getenv("FLUTTERWAVE_SECRET_KEY")
FLUTTERWAVE_BASE_URL = "https://api.flutterwave.com/v3"


class FlutterwaveError(Exception):
    """Raised when a Flutterwave request or response cannot be processed."""

    pass


class FlutterwaveBank(BaseModel):
    """Bank identifier and display fields returned by Flutterwave."""

    id: int
    code: str
    name: str


class FlutterwaveBanksResponse(BaseModel):
    """Provider status, message, and Nigerian bank results."""

    status: str
    message: str
    data: list[FlutterwaveBank]


async def get_nigerian_banks() -> FlutterwaveBanksResponse:
    """Fetch and validate the Nigerian bank directory from Flutterwave.

    Returns:
        The validated bank list response.

    Raises:
        FlutterwaveError: If credentials are missing, the request fails, or
            the provider response is invalid or unsuccessful.
    """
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

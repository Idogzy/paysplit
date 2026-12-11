
"""Dojah client operations and response models for identity verification."""

import os

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

load_dotenv()

DOJAH_APP_ID = os.getenv("DOJAH_APP_ID")
DOJAH_SECRET_KEY = os.getenv("DOJAH_SECRET_KEY")
DOJAH_BASE_URL = os.getenv(
    "DOJAH_BASE_URL",
    "https://sandbox.dojah.io"
).rstrip("/")


class DojahError(Exception):
    """Raised when a Dojah request or response cannot be processed."""

    pass


class BVNFieldResult(BaseModel):
    """Match status and optional confidence for one BVN identity field."""

    status: bool
    confidence_value: int | None = None


class BVNDetails(BaseModel):
    """Dojah's verification results for a BVN and identity attributes."""

    bvn: str
    first_name: BVNFieldResult | None = None
    last_name: BVNFieldResult | None = None
    date_of_birth: BVNFieldResult | None = None
    phone_number: BVNFieldResult | None = None


class BVNResponse(BaseModel):
    """Top-level response envelope for BVN verification."""

    entity: BVNDetails


async def _dojah_request(method: str, path: str, **kwargs) -> dict:
    """Send an authenticated request to the configured Dojah endpoint.

    Args:
        method: HTTP method for the request.
        path: API path appended to the configured Dojah base URL.
        **kwargs: Additional request options passed to ``httpx``.

    Returns:
        The decoded JSON response.

    Raises:
        DojahError: If credentials are missing, transport fails, the response
            is unsuccessful, or its body is invalid JSON.
    """
    if not DOJAH_APP_ID or not DOJAH_SECRET_KEY:
        raise DojahError("Dojah credentials are not configured")

    headers = {
        "AppId": DOJAH_APP_ID,
        "Authorization": DOJAH_SECRET_KEY
    }

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.request(
                method,
                f"{DOJAH_BASE_URL}{path}",
                headers=headers,
                **kwargs
            )
            response.raise_for_status()
            return response.json()

    except httpx.HTTPStatusError as error:
        raise DojahError(
            f"Dojah returned HTTP {error.response.status_code}"
        ) from error

    except httpx.RequestError as error:
        raise DojahError("Could not communicate with Dojah") from error

    except ValueError as error:
        raise DojahError("Dojah returned an invalid response") from error


async def verify_bvn(
    bvn: str,
    first_name: str | None = None,
    last_name: str | None = None,
    dob: str | None = None
) -> BVNDetails:
    """Verify a BVN and optionally compare supplied identity details.

    Args:
        bvn: Eleven-digit Bank Verification Number.
        first_name: Optional first name to compare with the provider record.
        last_name: Optional last name to compare with the provider record.
        dob: Optional date of birth supplied in the provider's expected format.

    Returns:
        The parsed BVN verification details.

    Raises:
        DojahError: If the BVN is invalid, the request fails, or the response
            does not match the expected schema.
    """
    if len(bvn) != 11 or not bvn.isdigit():
        raise DojahError("BVN must contain exactly 11 digits")

    params = {"bvn": bvn}

    if first_name:
        params["first_name"] = first_name

    if last_name:
        params["last_name"] = last_name

    if dob:
        params["dob"] = dob

    data = await _dojah_request(
        "GET",
        "/api/v1/kyc/bvn",
        params=params
    )

    try:
        return BVNResponse.model_validate(data).entity
    except ValidationError as error:
        raise DojahError(
            "Invalid BVN verification response from Dojah"
        ) from error


async def verify_liveness(image: str) -> dict:
    """Submit an image to Dojah for a liveness check.

    Args:
        image: Base64-encoded image content.

    Returns:
        The decoded liveness response.

    Raises:
        DojahError: If the image is empty or the provider request fails.
    """
    if not image.strip():
        raise DojahError("A selfie image is required")

    return await _dojah_request(
        "POST",
        "/api/v1/ml/liveness",
        json={"image": image}
    )

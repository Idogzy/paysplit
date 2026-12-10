
import asyncio
import os
import time

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError


load_dotenv()

MONNIFY_API_KEY = os.getenv("MONNIFY_API_KEY")
MONNIFY_SECRET_KEY = os.getenv("MONNIFY_SECRET_KEY")
MONNIFY_BASE_URL = os.getenv(
    "MONNIFY_BASE_URL",
    "https://sandbox.monnify.com"
).rstrip("/")


class MonnifyError(Exception):
    pass


class MonnifyAuthBody(BaseModel):
    accessToken: str
    expiresIn: int


class MonnifyAuthResponse(BaseModel):
    requestSuccessful: bool
    responseMessage: str
    responseBody: MonnifyAuthBody | None = None


_access_token: str | None = None
_token_expires_at = 0.0
_token_lock = asyncio.Lock()


async def get_access_token() -> str:
    global _access_token, _token_expires_at

    if not MONNIFY_API_KEY or not MONNIFY_SECRET_KEY:
        raise MonnifyError("Monnify credentials are not configured")

    if _access_token and time.monotonic() < _token_expires_at:
        return _access_token

    async with _token_lock:
        if _access_token and time.monotonic() < _token_expires_at:
            return _access_token

        url = f"{MONNIFY_BASE_URL}/api/v1/auth/login"

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(
                    url,
                    auth=httpx.BasicAuth(
                        MONNIFY_API_KEY,
                        MONNIFY_SECRET_KEY
                    )
                )

                response.raise_for_status()

        except httpx.HTTPStatusError as error:
            raise MonnifyError(
                f"Monnify authentication failed with status "
                f"{error.response.status_code}"
            ) from error

        except httpx.RequestError as error:
            raise MonnifyError(
                "Could not communicate with Monnify"
            ) from error

        try:
            data = MonnifyAuthResponse.model_validate(response.json())

        except ValidationError as error:
            raise MonnifyError(
                "Invalid authentication response from Monnify"
            ) from error

        if not data.requestSuccessful:
            raise MonnifyError(data.responseMessage)

        if data.responseBody is None:
            raise MonnifyError(
                "Monnify did not return an access token"
            )

        access_token = data.responseBody.accessToken
        expires_in = data.responseBody.expiresIn

        _access_token = access_token
        _token_expires_at = time.monotonic() + max(
            1,
            expires_in - min(60, expires_in // 10)
        )

        return access_token

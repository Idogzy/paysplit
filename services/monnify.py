import asyncio
import os
import time
import hashlib
import hmac

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError


load_dotenv()

MONNIFY_API_KEY = os.getenv("MONNIFY_API_KEY")
MONNIFY_SECRET_KEY = os.getenv("MONNIFY_SECRET_KEY")
MONNIFY_CONTRACT_CODE = os.getenv("MONNIFY_CONTRACT_CODE")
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


class ReservedBankAccount(BaseModel):
    bankCode: str | None = None
    bankName: str
    accountNumber: str
    accountName: str


class ReservedAccountBody(BaseModel):
    contractCode: str
    accountReference: str
    accountName: str
    currencyCode: str
    customerEmail: str
    customerName: str
    accounts: list[ReservedBankAccount]
    reservationReference: str
    reservedAccountType: str | None = None
    status: str


class ReservedAccountResponse(BaseModel):
    requestSuccessful: bool
    responseMessage: str
    responseBody: ReservedAccountBody | None = None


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

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(
                    f"{MONNIFY_BASE_URL}/api/v1/auth/login",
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

        if not data.requestSuccessful or data.responseBody is None:
            raise MonnifyError(data.responseMessage)

        _access_token = data.responseBody.accessToken
        _token_expires_at = time.monotonic() + max(
            1,
            data.responseBody.expiresIn - 60
        )

        return _access_token


async def create_reserved_account(
    account_reference: str,
    account_name: str,
    customer_email: str,
    customer_name: str,
    bvn: str
) -> ReservedAccountBody:

    if not MONNIFY_CONTRACT_CODE:
        raise MonnifyError("Monnify contract code is not configured")

    if len(bvn) != 11 or not bvn.isdigit():
        raise MonnifyError("Invalid BVN")

    token = await get_access_token()

    payload = {
        "accountReference": account_reference,
        "accountName": account_name,
        "currencyCode": "NGN",
        "contractCode": MONNIFY_CONTRACT_CODE,
        "customerEmail": customer_email,
        "customerName": customer_name,
        "bvn": bvn,
        "getAllAvailableBanks": True
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MONNIFY_BASE_URL}/api/v2/bank-transfer/reserved-accounts",
                headers={"Authorization": f"Bearer {token}"},
                json=payload
            )
            response.raise_for_status()

    except httpx.HTTPStatusError as error:
        raise MonnifyError(
            f"Reserved account request failed with status "
            f"{error.response.status_code}"
        ) from error

    except httpx.RequestError as error:
        raise MonnifyError(
            "Could not communicate with Monnify"
        ) from error

    try:
        data = ReservedAccountResponse.model_validate(response.json())
    except ValidationError as error:
        raise MonnifyError(
            "Invalid reserved account response from Monnify"
        ) from error

    if not data.requestSuccessful or data.responseBody is None:
        raise MonnifyError(data.responseMessage)

    if not data.responseBody.accounts:
        raise MonnifyError(
            "Monnify did not return a reserved bank account"
        )

    return data.responseBody


def verify_webhook_signature(
    payload: bytes,
    signature: str
) -> bool:
    if not MONNIFY_SECRET_KEY or not signature:
        return False

    expected_signature = hmac.new(
        MONNIFY_SECRET_KEY.encode(),
        payload,
        hashlib.sha512
    ).hexdigest()

    return hmac.compare_digest(
        expected_signature,
        signature
    )
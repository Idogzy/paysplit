"""Monnify API client, response schemas, and webhook verification helpers."""

import asyncio
import os
import time
import hashlib
import hmac

import httpx
import json
from decimal import Decimal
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
    """Raised when a Monnify request or response cannot be processed."""

    pass


class MonnifyAuthBody(BaseModel):
    """Authentication token details returned by Monnify."""

    accessToken: str
    expiresIn: int


class MonnifyAuthResponse(BaseModel):
    """Top-level Monnify authentication response."""

    requestSuccessful: bool
    responseMessage: str
    responseBody: MonnifyAuthBody | None = None


class ReservedBankAccount(BaseModel):
    """Reserved account details for one bank."""

    bankCode: str | None = None
    bankName: str
    accountNumber: str
    accountName: str


class ReservedAccountBody(BaseModel):
    """Reserved account information returned for a customer."""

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
    """Top-level Monnify reserved-account response."""

    requestSuccessful: bool
    responseMessage: str
    responseBody: ReservedAccountBody | None = None


_access_token: str | None = None
_token_expires_at = 0.0
_token_lock = asyncio.Lock()


async def get_access_token() -> str:
    """Return a cached Monnify access token or request a fresh one.

    Returns:
        A valid bearer token.

    Raises:
        MonnifyError: If credentials are missing or authentication fails.
    """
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
    """Request a reserved bank account for a customer.

    Args:
        account_reference: Client reference used to identify the reservation.
        account_name: Name to associate with the reserved account.
        customer_email: Customer email address.
        customer_name: Customer's full name.
        bvn: Customer's eleven-digit Bank Verification Number.

    Returns:
        The provider's reserved account details.

    Raises:
        MonnifyError: If configuration, BVN validation, communication, or
            response validation fails.
    """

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
    """Compare a webhook signature with the expected Monnify HMAC.

    Args:
        payload: Exact raw request body received from the provider.
        signature: Signature supplied with the webhook request.

    Returns:
        ``True`` when the signature matches; otherwise ``False``.
    """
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


async def validate_bank_account(
    account_number: str,
    bank_code: str
) -> dict:
    """Ask Monnify to resolve a bank account number and bank code.

    Args:
        account_number: Destination account number.
        bank_code: Monnify bank identifier.

    Returns:
        Provider account validation details.

    Raises:
        MonnifyError: If the request fails or the provider reports failure.
    """

    token = await get_access_token()

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                f"{MONNIFY_BASE_URL}/api/v2/disbursements/account/validate",
                headers={"Authorization": f"Bearer {token}"},
                params={
                    "accountNumber": account_number,
                    "bankCode": bank_code
                }
            )
            response.raise_for_status()

    except httpx.HTTPStatusError as error:
        raise MonnifyError(
            f"Account validation failed: HTTP {error.response.status_code}"
        ) from error

    except httpx.RequestError as error:
        raise MonnifyError(
            "Could not communicate with Monnify"
        ) from error

    data = response.json()

    if not data.get("requestSuccessful") or not data.get("responseBody"):
        raise MonnifyError(data.get("responseMessage", "Account validation failed"))

    return data["responseBody"]



async def initiate_single_transfer(
    amount_kobo: int,
    reference: str,
    narration: str,
    bank_code: str,
    account_number: str,
    account_name: str
) -> dict:
    """Submit a single NGN transfer to Monnify.

    Args:
        amount_kobo: Positive transfer amount in kobo.
        reference: Unique client transfer reference.
        narration: Description sent with the transfer.
        bank_code: Destination bank identifier.
        account_number: Destination account number.
        account_name: Destination account holder's name.

    Returns:
        Provider details for the initiated transfer.

    Raises:
        MonnifyError: If configuration, validation, transport, or provider
            response handling fails.
    """

    source_account = os.getenv("MONNIFY_DISBURSEMENT_ACCOUNT")

    if not source_account:
        raise MonnifyError(
            "Monnify disbursement source account is not configured"
        )

    if amount_kobo <= 0:
        raise MonnifyError("Transfer amount must be positive")

    token = await get_access_token()

    amount_naira = Decimal(amount_kobo) / Decimal("100")

    payload = {
        "amount": "__AMOUNT__",
        "reference": reference,
        "narration": narration,
        "destinationBankCode": bank_code,
        "destinationAccountNumber": account_number,
        "destinationAccountName": account_name,
        "currency": "NGN",
        "sourceAccountNumber": source_account
    }

    body = json.dumps(payload).replace(
        '"__AMOUNT__"',
        format(amount_naira, ".2f")
    )

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MONNIFY_BASE_URL}/api/v2/disbursements/single",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json"
                },
                content=body
            )
            response.raise_for_status()

    except httpx.HTTPStatusError as error:
        raise MonnifyError(
            f"Transfer request failed: HTTP {error.response.status_code}"
        ) from error

    except httpx.RequestError as error:
        raise MonnifyError(
            "Transfer outcome is uncertain. Reconcile before retrying."
        ) from error

    try:
        data = response.json()
    except ValueError as error:
        raise MonnifyError(
            "Invalid transfer response from Monnify"
        ) from error

    if not data.get("requestSuccessful") or not data.get("responseBody"):
        raise MonnifyError(
            data.get("responseMessage", "Monnify transfer request failed")
        )

    return data["responseBody"]


async def authorize_single_transfer(
    reference: str,
    authorization_code: str
) -> dict:
    """Authorize a pending transfer with its provider authorization code.

    Args:
        reference: Reference of the pending transfer.
        authorization_code: One-time authorization code from the provider.

    Returns:
        Provider details for the authorized transfer.

    Raises:
        MonnifyError: If the request fails or its outcome cannot be confirmed.
    """

    token = await get_access_token()

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MONNIFY_BASE_URL}/api/v2/disbursements/single/validate-otp",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "reference": reference,
                    "authorizationCode": authorization_code
                }
            )
            response.raise_for_status()

    except httpx.HTTPStatusError as error:
        raise MonnifyError(
            f"Transfer authorization failed: HTTP {error.response.status_code}"
        ) from error

    except httpx.RequestError as error:
        raise MonnifyError(
            "Authorization outcome is uncertain. Reconcile before retrying."
        ) from error

    try:
        data = response.json()
    except ValueError as error:
        raise MonnifyError(
            "Invalid authorization response from Monnify"
        ) from error

    if not data.get("requestSuccessful") or not data.get("responseBody"):
        raise MonnifyError(
            data.get("responseMessage", "Transfer authorization failed")
        )

    return data["responseBody"]


async def get_single_transfer_status(reference: str) -> dict:
    """Retrieve the provider's current state for a single transfer.

    Args:
        reference: Client or provider reference for the transfer.

    Returns:
        Provider transfer status details.

    Raises:
        MonnifyError: If the request fails or the provider returns no status.
    """

    token = await get_access_token()

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                f"{MONNIFY_BASE_URL}/api/v2/disbursements/single/summary",
                headers={"Authorization": f"Bearer {token}"},
                params={"reference": reference}
            )
            response.raise_for_status()

    except httpx.HTTPStatusError as error:
        raise MonnifyError(
            f"Transfer status request failed: HTTP {error.response.status_code}"
        ) from error

    except httpx.RequestError as error:
        raise MonnifyError(
            "Could not retrieve transfer status"
        ) from error

    data = response.json()

    if not data.get("requestSuccessful") or not data.get("responseBody"):
        raise MonnifyError(
            data.get("responseMessage", "Could not retrieve transfer status")
        )

    return data["responseBody"]
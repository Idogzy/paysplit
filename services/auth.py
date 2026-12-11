
"""Authentication and password-management operations backed by Supabase."""

import logging

import httpx
from supabase_auth.types import AuthResponse

from core.supabase import (
    SUPABASE_URL,
    SUPABASE_PUBLISHABLE_KEY,
    create_supabase_client
)


logger = logging.getLogger(__name__)


async def register_user(
    full_name: str,
    email: str,
    password: str
) -> AuthResponse:
    """Register a user with Supabase Auth.

    Args:
        full_name: Name stored in the Supabase user metadata.
        email: Email address used for registration.
        password: Plaintext password submitted to Supabase over HTTPS.

    Returns:
        The Supabase authentication response.
    """
    supabase = await create_supabase_client()

    response = await supabase.auth.sign_up({
        "email": email,
        "password": password,
        "options": {
            "data": {
                "full_name": full_name
            }
        }
    })

    return response


async def login_user(
    email: str,
    password: str
) -> dict:
    """Authenticate with Supabase using an email and password.

    Args:
        email: Registered email address.
        password: Account password.

    Returns:
        The token response returned by Supabase.

    Raises:
        ValueError: If Supabase credentials are not configured.
        httpx.HTTPStatusError: If Supabase rejects the request.
        httpx.RequestError: If the authentication service cannot be reached.
    """
    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        raise ValueError("Supabase credentials are not configured")

    headers = {
        "apikey": SUPABASE_PUBLISHABLE_KEY,
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{SUPABASE_URL.rstrip('/')}/auth/v1/token?grant_type=password",
            headers=headers,
            json={
                "email": email,
                "password": password
            }
        )

        response.raise_for_status()
        return response.json()


async def request_password_reset(email: str) -> None:
    """Ask Supabase to send a password-recovery email.

    Args:
        email: Email address associated with the account.

    Raises:
        ValueError: If credentials are missing or Supabase rejects recovery.
        httpx.RequestError: If the authentication service cannot be reached.
    """
    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        raise ValueError("Supabase credentials are not configured")

    headers = {
        "apikey": SUPABASE_PUBLISHABLE_KEY,
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{SUPABASE_URL.rstrip('/')}/auth/v1/recover",
            headers=headers,
            json={"email": email}
        )

        if response.is_error:
            logger.error(
                "Supabase recovery error: HTTP %s — %s",
                response.status_code,
                response.text
            )
            raise ValueError(
                f"Supabase recovery failed with HTTP {response.status_code}"
            )


async def update_user_password(
    access_token: str,
    refresh_token: str,
    new_password: str
) -> None:
    """Update an account password using the supplied access token.

    Args:
        access_token: Access token authorizing the user update.
        refresh_token: Recovery refresh token accepted by the service API.
        new_password: Replacement account password.

    Raises:
        ValueError: If Supabase credentials are not configured.
        httpx.HTTPStatusError: If Supabase rejects the update.
        httpx.RequestError: If the authentication service cannot be reached.
    """
    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        raise ValueError("Supabase credentials are not configured")

    headers = {
        "apikey": SUPABASE_PUBLISHABLE_KEY,
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.put(
            f"{SUPABASE_URL.rstrip('/')}/auth/v1/user",
            headers=headers,
            json={"password": new_password}
        )

        response.raise_for_status()

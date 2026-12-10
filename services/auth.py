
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

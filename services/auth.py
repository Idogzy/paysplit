from supabase_auth.types import AuthResponse

from core.supabase import create_supabase_client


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


async def login_user(email: str, password: str) -> AuthResponse:
    supabase = await create_supabase_client()

    response = await supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    return response


async def request_password_reset(email: str) -> None:
    supabase = await create_supabase_client()

    await supabase.auth.reset_password_for_email(email)
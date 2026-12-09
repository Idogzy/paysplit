import os

from supabase import AsyncClient, create_async_client
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY")

async def create_supabase_client() -> AsyncClient:
    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        raise ValueError("Supabase credentials are not configured")

    return await create_async_client(
        SUPABASE_URL,
        SUPABASE_PUBLISHABLE_KEY
    )
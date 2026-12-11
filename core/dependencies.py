"""FastAPI dependencies for shared application resources."""

from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession
from core.database import AsyncSessionLocal

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield a database session and close it when the request completes.

    Yields:
        An asynchronous SQLAlchemy session.
    """
    async with AsyncSessionLocal() as session:
        yield session
from core.database import Base, engine
from models import User

async def create_tables():
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
from core.database import Base, engine
import models

_ = models.__all__


async def create_tables():
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
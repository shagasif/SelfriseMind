from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session for FastAPI route dependencies."""
    async with AsyncSessionLocal() as session:
        yield session


async def check_db_connection() -> bool:
    """Verify that PostgreSQL responds to a simple SELECT 1 query."""
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return True

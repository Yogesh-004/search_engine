from __future__ import annotations

from collections.abc import AsyncGenerator
from functools import lru_cache

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from shared.core.config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine(database_url: str | None = None):
    settings = get_settings()
    url = database_url or settings.database_url
    return create_async_engine(
        url,
        echo=settings.debug,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
    )


@lru_cache
def get_session_factory(database_url: str | None = None) -> async_sessionmaker:
    return async_sessionmaker(get_engine(database_url), class_=AsyncSession, expire_on_commit=False)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with get_session_factory()() as session:
        yield session


async def init_db() -> None:
    from shared.models import Base as ModelsBase  # noqa: F401

    async with get_engine().begin() as conn:
        await conn.run_sync(ModelsBase.metadata.create_all)


async def ping_db() -> bool:
    try:
        async with get_engine().connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def session_scope() -> AsyncGenerator[AsyncSession, None]:
    return get_session()

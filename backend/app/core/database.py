from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for all SQLAlchemy ORM models."""


class DatabaseManager:
    """Owns the async SQLAlchemy engine and session factory for an app instance."""

    def __init__(self, database_url: str) -> None:
        self._ensure_sqlite_parent_dir(database_url)
        self.engine: AsyncEngine = create_async_engine(database_url, future=True)
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    @staticmethod
    def _ensure_sqlite_parent_dir(database_url: str) -> None:
        prefix = "sqlite+aiosqlite:///"
        if database_url.startswith(prefix):
            raw_path = database_url.removeprefix(prefix)
            if raw_path and raw_path != ":memory:":
                Path(raw_path).parent.mkdir(parents=True, exist_ok=True)

    async def create_tables(self) -> None:
        """Create ORM tables if they do not exist."""
        import app.models.orm  # noqa: F401

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def check_connection(self) -> bool:
        """Verify database connectivity."""
        async with self.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True

    async def dispose(self) -> None:
        """Dispose connection pool cleanly on shutdown."""
        await self.engine.dispose()


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding an async DB session per request."""
    db: DatabaseManager = request.app.state.db
    async with db.session_factory() as session:
        yield session

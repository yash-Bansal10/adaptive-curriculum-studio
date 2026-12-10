from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.orm import UserModel


@dataclass(slots=True)
class UserRecord:
    """Domain representation of a persisted user."""

    id: str
    email: str
    full_name: str
    role: str
    password_hash: str
    created_at: datetime


class UserRepositoryProtocol(Protocol):
    """Repository contract for user persistence."""

    async def get_by_email(self, email: str) -> UserRecord | None: ...

    async def get_by_id(self, user_id: str) -> UserRecord | None: ...

    async def create(
        self, email: str, full_name: str, role: str, password_hash: str
    ) -> UserRecord: ...


class SQLiteUserRepository:
    """SQLAlchemy async repository backed by SQLite."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_record(model: UserModel) -> UserRecord:
        return UserRecord(
            id=model.id,
            email=model.email,
            full_name=model.full_name,
            role=model.role,
            password_hash=model.password_hash,
            created_at=model.created_at,
        )

    async def get_by_email(self, email: str) -> UserRecord | None:
        stmt = select(UserModel).where(UserModel.email == email)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_record(model) if model else None

    async def get_by_id(self, user_id: str) -> UserRecord | None:
        stmt = select(UserModel).where(UserModel.id == user_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_record(model) if model else None

    async def create(
        self, email: str, full_name: str, role: str, password_hash: str
    ) -> UserRecord:
        model = UserModel(
            email=email,
            full_name=full_name,
            role=role,
            password_hash=password_hash,
        )
        self._session.add(model)
        await self._session.commit()
        await self._session.refresh(model)
        return self._to_record(model)

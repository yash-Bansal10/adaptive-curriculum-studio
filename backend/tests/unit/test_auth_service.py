import secrets
from datetime import UTC, datetime

import pytest

from app.core.config import Settings
from app.core.exceptions import DomainConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.modules.auth.repository import UserRecord
from app.modules.auth.schemas import LoginRequest, RegisterRequest
from app.modules.auth.service import AuthService


class InMemoryUserRepo:
    def __init__(self) -> None:
        self._users: dict[str, UserRecord] = {}

    async def get_by_email(self, email: str) -> UserRecord | None:
        return next((u for u in self._users.values() if u.email == email), None)

    async def get_by_id(self, user_id: str) -> UserRecord | None:
        return self._users.get(user_id)

    async def create(
        self, email: str, full_name: str, role: str, password_hash: str
    ) -> UserRecord:
        record = UserRecord(
            id=f"user-{len(self._users) + 1}",
            email=email,
            full_name=full_name,
            role=role,
            password_hash=password_hash,
            created_at=datetime.now(UTC),
        )
        self._users[record.id] = record
        return record


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("SecurePass123!")
    assert hashed != "SecurePass123!"
    assert verify_password("SecurePass123!", hashed) is True
    assert verify_password("WrongPass123!", hashed) is False


def test_jwt_roundtrip_and_invalid_tokens() -> None:
    secret = secrets.token_urlsafe(32)
    token = create_access_token(subject="user-1", role="student", secret=secret, expires_minutes=15)
    payload = decode_access_token(token=token, secret=secret)
    assert payload["sub"] == "user-1"
    assert payload["role"] == "student"

    with pytest.raises(UnauthorizedError):
        decode_access_token(token=f"{token}tampered", secret=secret)

    expired = create_access_token(
        subject="user-1", role="student", secret=secret, expires_minutes=-5
    )
    with pytest.raises(UnauthorizedError):
        decode_access_token(token=expired, secret=secret)


async def test_auth_service_register_normalizes_and_blocks_duplicate() -> None:
    repo = InMemoryUserRepo()
    settings = Settings(jwt_secret_key=secrets.token_urlsafe(32))
    service = AuthService(user_repo=repo, settings=settings)

    res = await service.register(
        RegisterRequest(
            email="Alice@Example.COM",
            full_name="Alice",
            password="Password123!",
            role="student",
        )
    )
    assert res.user.email == "alice@example.com"
    assert res.access_token

    with pytest.raises(DomainConflictError) as exc_info:
        await service.register(
            RegisterRequest(
                email="alice@example.com",
                full_name="Alice 2",
                password="Password123!",
                role="teacher",
            )
        )
    assert exc_info.value.code == "EMAIL_ALREADY_EXISTS"


async def test_auth_service_login_rejects_bad_credentials_uniformly() -> None:
    repo = InMemoryUserRepo()
    settings = Settings(jwt_secret_key=secrets.token_urlsafe(32))
    service = AuthService(user_repo=repo, settings=settings)

    await service.register(
        RegisterRequest(
            email="bob@example.com",
            full_name="Bob",
            password="Password123!",
            role="teacher",
        )
    )

    ok = await service.login(LoginRequest(email="BOB@example.com", password="Password123!"))
    assert ok.user.role == "teacher"

    with pytest.raises(UnauthorizedError) as bad_email:
        await service.login(LoginRequest(email="nobody@example.com", password="Password123!"))
    with pytest.raises(UnauthorizedError) as bad_pw:
        await service.login(LoginRequest(email="bob@example.com", password="WrongPassword!"))

    assert bad_email.value.message == bad_pw.value.message == "Invalid email or password."

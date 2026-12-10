from app.core.config import Settings
from app.core.exceptions import DomainConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.modules.auth.repository import UserRecord, UserRepositoryProtocol
from app.modules.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserPublicDTO


class AuthService:
    """Handles account registration, credential verification, and JWT issuance."""

    def __init__(self, user_repo: UserRepositoryProtocol, settings: Settings) -> None:
        self._user_repo = user_repo
        self._settings = settings

    def _build_token_response(self, user: UserRecord) -> TokenResponse:
        token = create_access_token(
            subject=user.id,
            role=user.role,
            secret=self._settings.jwt_secret_key,
            expires_minutes=self._settings.jwt_expire_minutes,
            algorithm=self._settings.jwt_algorithm,
        )
        return TokenResponse(
            access_token=token,
            user=UserPublicDTO.model_validate(user),
        )

    async def register(self, payload: RegisterRequest) -> TokenResponse:
        normalized_email = payload.email.lower().strip()
        existing = await self._user_repo.get_by_email(normalized_email)
        if existing is not None:
            raise DomainConflictError(
                code="EMAIL_ALREADY_EXISTS",
                message="An account with this email already exists.",
            )

        password_hash = hash_password(payload.password)
        user = await self._user_repo.create(
            email=normalized_email,
            full_name=payload.full_name.strip(),
            role=payload.role,
            password_hash=password_hash,
        )
        return self._build_token_response(user)

    async def login(self, payload: LoginRequest) -> TokenResponse:
        normalized_email = payload.email.lower().strip()
        user = await self._user_repo.get_by_email(normalized_email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password.")
        return self._build_token_response(user)

    async def get_user_by_id(self, user_id: str) -> UserPublicDTO:
        user = await self._user_repo.get_by_id(user_id)
        if user is None:
            raise UnauthorizedError("Authenticated user no longer exists.")
        return UserPublicDTO.model_validate(user)

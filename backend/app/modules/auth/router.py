from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.dependencies import get_auth_service, get_current_user
from app.modules.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserPublicDTO
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    """Register a new student or teacher account and return a JWT token."""
    return await service.register(payload)


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
async def login(
    payload: LoginRequest,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    """Authenticate an existing account and return a JWT token."""
    return await service.login(payload)


@router.get("/me", response_model=UserPublicDTO, status_code=status.HTTP_200_OK)
async def get_me(
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
) -> UserPublicDTO:
    """Return the currently authenticated user's public profile."""
    return current_user

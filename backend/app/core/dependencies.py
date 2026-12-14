from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.database import get_db_session
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.modules.agents.runner import StructuredAgentRunner
from app.modules.assignments.service import AssignmentService
from app.modules.auth.repository import SQLiteUserRepository
from app.modules.auth.schemas import UserPublicDTO, UserRole
from app.modules.auth.service import AuthService
from app.modules.curriculum.service import CurriculumService
from app.modules.explainer.service import ExplainerService
from app.modules.learners.repository import (
    SQLiteAssignmentRepository,
    SQLiteCurriculumDAGRepository,
    SQLiteLearnerRepository,
    SQLiteTelemetryMetricRepository,
)
from app.modules.learners.service import LearnerService
from app.modules.reminders.service import StudyReminderService
from app.modules.syllabus.repository import SQLiteLocalRAGSyllabusRepository
from app.modules.syllabus.service import SyllabusService
from app.modules.telemetry.service import TelemetryBus, TelemetryService
from app.providers.llm.base import LLMProviderProtocol
from app.providers.llm.router import FailoverCachedLLMRouter
from app.providers.pdf_parser import PyPDFParser
from app.providers.sandbox.python_runner import PythonSandboxRunner
from app.providers.vector_store import VectorStoreProtocol

_bearer_scheme = HTTPBearer(auto_error=False)


def get_app_settings(request: Request) -> Settings:
    """Return Settings attached to the active FastAPI app state."""
    return request.app.state.settings


def get_auth_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> AuthService:
    """Wire AuthService with SQLiteUserRepository."""
    return AuthService(user_repo=SQLiteUserRepository(session), settings=settings)


def get_vector_store(request: Request) -> VectorStoreProtocol:
    """Return local BM25/Chroma vector store initialized on app startup."""
    return request.app.state.vector_store


def get_syllabus_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    vector_store: Annotated[VectorStoreProtocol, Depends(get_vector_store)],
) -> SyllabusService:
    """Wire SyllabusService with PyPDFParser and SQLiteLocalRAGSyllabusRepository."""
    repo = SQLiteLocalRAGSyllabusRepository(session=session, vector_store=vector_store)
    return SyllabusService(
        parser=PyPDFParser(),
        repo=repo,
        max_upload_bytes=settings.max_upload_bytes,
    )


def get_learner_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    vector_store: Annotated[VectorStoreProtocol, Depends(get_vector_store)],
) -> LearnerService:
    """Wire LearnerService with SQLite repositories."""
    return LearnerService(
        learner_repo=SQLiteLearnerRepository(session),
        syllabus_repo=SQLiteLocalRAGSyllabusRepository(session=session, vector_store=vector_store),
    )


def get_telemetry_bus(request: Request) -> TelemetryBus:
    """Return shared SSE TelemetryBus stored on app state."""
    return request.app.state.telemetry_bus


def get_telemetry_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    bus: Annotated[TelemetryBus, Depends(get_telemetry_bus)],
) -> TelemetryService:
    """Wire TelemetryService with SQLite metric persistence and SSE bus."""
    return TelemetryService(metric_repo=SQLiteTelemetryMetricRepository(session), bus=bus)


def get_llm_router(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> LLMProviderProtocol:
    """Return FailoverCachedLLMRouter (or test override attached to app.state)."""
    override = getattr(request.app.state, "llm_router_override", None)
    if override is not None:
        return override
    return FailoverCachedLLMRouter.from_settings(
        settings=settings,
        cache_repo=SQLiteTelemetryMetricRepository(session),
    )


def get_agent_runner(
    llm: Annotated[LLMProviderProtocol, Depends(get_llm_router)],
    telemetry: Annotated[TelemetryService, Depends(get_telemetry_service)],
) -> StructuredAgentRunner:
    """Wire shared DRY StructuredAgentRunner."""
    return StructuredAgentRunner(llm=llm, telemetry=telemetry)


def get_curriculum_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    vector_store: Annotated[VectorStoreProtocol, Depends(get_vector_store)],
    runner: Annotated[StructuredAgentRunner, Depends(get_agent_runner)],
    telemetry: Annotated[TelemetryService, Depends(get_telemetry_service)],
) -> CurriculumService:
    """Wire CurriculumService with repositories, LangGraph runner, and telemetry."""
    return CurriculumService(
        syllabus_repo=SQLiteLocalRAGSyllabusRepository(session=session, vector_store=vector_store),
        learner_repo=SQLiteLearnerRepository(session),
        dag_repo=SQLiteCurriculumDAGRepository(session),
        assignment_repo=SQLiteAssignmentRepository(session),
        runner=runner,
        telemetry=telemetry,
    )


def get_assignment_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    vector_store: Annotated[VectorStoreProtocol, Depends(get_vector_store)],
    runner: Annotated[StructuredAgentRunner, Depends(get_agent_runner)],
    telemetry: Annotated[TelemetryService, Depends(get_telemetry_service)],
) -> AssignmentService:
    """Wire AssignmentService with repositories, sandbox runner, and telemetry."""
    return AssignmentService(
        syllabus_repo=SQLiteLocalRAGSyllabusRepository(session=session, vector_store=vector_store),
        learner_repo=SQLiteLearnerRepository(session),
        dag_repo=SQLiteCurriculumDAGRepository(session),
        assignment_repo=SQLiteAssignmentRepository(session),
        runner=runner,
        telemetry=telemetry,
        sandbox=PythonSandboxRunner(timeout_seconds=3.0),
    )


def get_explainer_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    vector_store: Annotated[VectorStoreProtocol, Depends(get_vector_store)],
    runner: Annotated[StructuredAgentRunner, Depends(get_agent_runner)],
) -> ExplainerService:
    """Wire ExplainerService with repositories, StructuredAgentRunner, and safe videos dir."""
    return ExplainerService(
        dag_repo=SQLiteCurriculumDAGRepository(session),
        syllabus_repo=SQLiteLocalRAGSyllabusRepository(session=session, vector_store=vector_store),
        assignment_repo=SQLiteAssignmentRepository(session),
        learner_repo=SQLiteLearnerRepository(session),
        agent_runner=runner,
        videos_dir=settings.videos_path,
    )


def get_study_reminder_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    vector_store: Annotated[VectorStoreProtocol, Depends(get_vector_store)],
    runner: Annotated[StructuredAgentRunner, Depends(get_agent_runner)],
    telemetry: Annotated[TelemetryService, Depends(get_telemetry_service)],
) -> StudyReminderService:
    """Wire independent StudyReminderService with repositories, runner, and telemetry."""
    return StudyReminderService(
        syllabus_repo=SQLiteLocalRAGSyllabusRepository(session=session, vector_store=vector_store),
        learner_repo=SQLiteLearnerRepository(session),
        dag_repo=SQLiteCurriculumDAGRepository(session),
        assignment_repo=SQLiteAssignmentRepository(session),
        runner=runner,
        telemetry=telemetry,
    )


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserPublicDTO:
    """Validate Bearer JWT and resolve the authenticated UserPublicDTO."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Authentication required.")

    payload = decode_access_token(
        token=credentials.credentials,
        secret=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return await auth_service.get_user_by_id(str(payload["sub"]))


def require_role(*allowed_roles: UserRole) -> Callable[..., UserPublicDTO]:
    """Dependency enforcing that the authenticated user has one of allowed_roles."""

    async def _guard(
        user: Annotated[UserPublicDTO, Depends(get_current_user)],
    ) -> UserPublicDTO:
        if user.role not in allowed_roles:
            raise ForbiddenError("Insufficient role permissions for this action.")
        return user

    return _guard

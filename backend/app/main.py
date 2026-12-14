from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings
from app.core.database import DatabaseManager
from app.core.exceptions import register_exception_handlers
from app.modules.assignments.router import router as assignments_router
from app.modules.auth.router import router as auth_router
from app.modules.curriculum.router import router as curriculum_router
from app.modules.explainer.router import router as explainer_router
from app.modules.learners.router import router as learners_router
from app.modules.reminders.router import router as reminders_router
from app.modules.syllabus.router import router as syllabus_router
from app.modules.telemetry.router import router as telemetry_router
from app.modules.telemetry.service import TelemetryBus
from app.providers.vector_store import LocalBM25ChromaStore
from app.schemas.common import HealthResponse

health_router = APIRouter(prefix="/api", tags=["health"])


@health_router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def health_check(request: Request) -> HealthResponse:
    """Verify application and SQLite database readiness."""
    db: DatabaseManager = request.app.state.db
    await db.check_connection()
    return HealthResponse(status="ok", database="ok")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        Path(resolved_settings.chroma_path).mkdir(parents=True, exist_ok=True)
        resolved_settings.videos_path.mkdir(parents=True, exist_ok=True)
        db_manager = DatabaseManager(resolved_settings.database_url)
        await db_manager.create_tables()
        app.state.settings = resolved_settings
        app.state.db = db_manager
        app.state.vector_store = LocalBM25ChromaStore(resolved_settings.chroma_path)
        app.state.telemetry_bus = TelemetryBus()
        try:
            yield
        finally:
            await db_manager.dispose()

    app = FastAPI(title=resolved_settings.app_name, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(syllabus_router)
    app.include_router(learners_router)
    app.include_router(curriculum_router)
    app.include_router(assignments_router)
    app.include_router(telemetry_router)
    app.include_router(explainer_router)
    app.include_router(reminders_router)
    return app


app = create_app()

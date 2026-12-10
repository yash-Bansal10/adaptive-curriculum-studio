import secrets
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Provide isolated temp SQLite/Chroma settings for each test."""
    db_file = tmp_path / "test.db"
    chroma_dir = tmp_path / "chroma"
    videos_dir = tmp_path / "videos"
    videos_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        database_url=f"sqlite+aiosqlite:///{db_file.as_posix()}",
        chroma_path=str(chroma_dir),
        videos_dir=str(videos_dir),
        jwt_secret_key=secrets.token_urlsafe(32),
        gemini_api_key="",
        groq_api_key="",
    )


@pytest.fixture
async def client(test_settings: Settings) -> AsyncClient:
    """Yield an async HTTP client bound to a fresh FastAPI app instance."""
    app = create_app(settings=test_settings)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            yield ac

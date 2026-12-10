from fastapi import APIRouter
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.exceptions import DomainValidationError
from app.main import create_app


async def test_health_endpoint_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"


async def test_app_error_maps_to_consistent_api_error_shape(test_settings: Settings) -> None:
    app = create_app(settings=test_settings)
    probe_router = APIRouter()

    @probe_router.get("/api/_test_error")
    async def trigger_error() -> None:
        raise DomainValidationError("Bad field value", details={"field": "topic"})

    app.include_router(probe_router)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            response = await ac.get("/api/_test_error")

    assert response.status_code == 422
    assert response.json() == {
        "error": {
            "code": "VALIDATION_ERROR",
            "message": "Bad field value",
            "details": {"field": "topic"},
        }
    }

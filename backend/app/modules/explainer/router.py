from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import FileResponse

from app.core.dependencies import get_current_user, get_explainer_service
from app.modules.auth.schemas import UserPublicDTO
from app.modules.explainer.schemas import ExplainerResponseDTO, ExportFormat
from app.modules.explainer.service import ExplainerService

router = APIRouter(prefix="/api/explainer", tags=["explainer"])


@router.get(
    "/videos/{filename:path}",
    status_code=status.HTTP_200_OK,
)
async def stream_prebaked_video(
    filename: str,
    service: Annotated[ExplainerService, Depends(get_explainer_service)],
) -> FileResponse:
    """Serve a path-validated pre-baked NotebookLM MP4 overview."""
    path = service.resolve_safe_video_path(filename)
    return FileResponse(path=path, media_type="video/mp4", filename=path.name)


@router.get(
    "/{curriculum_id}/nodes/{node_key}",
    response_model=ExplainerResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def get_node_explainer(
    curriculum_id: str,
    node_key: str,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[ExplainerService, Depends(get_explainer_service)],
    session_id: str | None = None,
) -> ExplainerResponseDTO:
    """Return either a pre-baked NotebookLM video URL or live Mermaid slide walkthrough."""
    return await service.get_node_explainer(
        user=current_user,
        curriculum_id=curriculum_id,
        node_key=node_key,
        session_id=session_id,
    )


@router.get("/export/{curriculum_id}", status_code=status.HTTP_200_OK)
async def export_curriculum_pack(
    curriculum_id: str,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[ExplainerService, Depends(get_explainer_service)],
    fmt: Annotated[ExportFormat, Query(alias="format")] = "teacher",
) -> Response:
    """Download a NotebookLM Source Pack or Teacher Curriculum/Rubric Markdown pack."""
    markdown = await service.build_export_markdown(
        user=current_user,
        curriculum_id=curriculum_id,
        fmt=fmt,
    )
    filename = f"{fmt}-pack-{curriculum_id[:8]}.md"
    return Response(
        content=markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

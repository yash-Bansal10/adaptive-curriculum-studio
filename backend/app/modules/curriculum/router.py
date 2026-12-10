from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.dependencies import get_current_user, get_curriculum_service
from app.modules.auth.schemas import UserPublicDTO
from app.modules.curriculum.schemas import (
    CurriculumDetailDTO,
    DiagnosticRequest,
    DiagnosticResponse,
    GenerateCurriculumRequest,
)
from app.modules.curriculum.service import CurriculumService
from app.modules.learners.schemas import CurriculumDAGDTO

router = APIRouter(prefix="/api/curriculum", tags=["curriculum"])


@router.post("/diagnostic", response_model=DiagnosticResponse, status_code=status.HTTP_200_OK)
async def create_diagnostic_quiz(
    payload: DiagnosticRequest,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[CurriculumService, Depends(get_curriculum_service)],
) -> DiagnosticResponse:
    """Generate 3 live syllabus-grounded diagnostic questions."""
    return await service.generate_diagnostic(user=current_user, payload=payload)


@router.post("/generate", response_model=CurriculumDAGDTO, status_code=status.HTTP_201_CREATED)
async def generate_curriculum_dag(
    payload: GenerateCurriculumRequest,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[CurriculumService, Depends(get_curriculum_service)],
) -> CurriculumDAGDTO:
    """Run Profiler -> Architect <-> Critic to generate and persist an acyclic Curriculum DAG."""
    return await service.generate_curriculum(user=current_user, payload=payload)


@router.get("", response_model=list[CurriculumDAGDTO], status_code=status.HTTP_200_OK)
async def list_curricula(
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[CurriculumService, Depends(get_curriculum_service)],
) -> list[CurriculumDAGDTO]:
    """List curricula belonging to the authenticated user."""
    return await service.list_curricula(user=current_user)


@router.get("/{curriculum_id}", response_model=CurriculumDetailDTO, status_code=status.HTTP_200_OK)
async def get_curriculum_detail(
    curriculum_id: str,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[CurriculumService, Depends(get_curriculum_service)],
) -> CurriculumDetailDTO:
    """Fetch full Curriculum DAG, assignments, learner profile, and misconceptions."""
    return await service.get_curriculum_detail(user=current_user, curriculum_id=curriculum_id)

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.dependencies import get_assignment_service, get_current_user
from app.modules.assignments.schemas import (
    EvaluationResponseDTO,
    GenerateAssignmentRequest,
    SubmitAnswerRequest,
)
from app.modules.assignments.service import AssignmentService
from app.modules.auth.schemas import UserPublicDTO
from app.modules.learners.schemas import AssignmentDTO

router = APIRouter(prefix="/api/assignments", tags=["assignments"])


@router.post("/generate", response_model=AssignmentDTO, status_code=status.HTTP_201_CREATED)
async def generate_assignment(
    payload: GenerateAssignmentRequest,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[AssignmentService, Depends(get_assignment_service)],
) -> AssignmentDTO:
    """Generate a Critic-verified assignment calibrated to a DAG node."""
    return await service.generate_assignment(user=current_user, payload=payload)


@router.post(
    "/{assignment_id}/submit",
    response_model=EvaluationResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def submit_assignment_answer(
    assignment_id: str,
    payload: SubmitAnswerRequest,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[AssignmentService, Depends(get_assignment_service)],
) -> EvaluationResponseDTO:
    """Grade student submission, run Python sandbox if needed, and adapt the DAG."""
    return await service.submit_answer(
        user=current_user,
        assignment_id=assignment_id,
        payload=payload,
    )

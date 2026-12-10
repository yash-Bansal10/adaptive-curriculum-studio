from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.dependencies import get_current_user, get_learner_service
from app.modules.auth.schemas import UserPublicDTO
from app.modules.learners.schemas import LearnerCreateRequest, LearnerDTO
from app.modules.learners.service import LearnerService

router = APIRouter(prefix="/api/learners", tags=["learners"])


@router.post("", response_model=LearnerDTO, status_code=status.HTTP_201_CREATED)
async def create_learner(
    payload: LearnerCreateRequest,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[LearnerService, Depends(get_learner_service)],
) -> LearnerDTO:
    """Create a learner profile linked to an ingested syllabus."""
    return await service.create_learner(user=current_user, payload=payload)


@router.get("/{learner_id}", response_model=LearnerDTO, status_code=status.HTTP_200_OK)
async def get_learner(
    learner_id: str,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[LearnerService, Depends(get_learner_service)],
) -> LearnerDTO:
    """Retrieve a learner profile and its diagnosed misconceptions."""
    return await service.get_learner(user=current_user, learner_id=learner_id)

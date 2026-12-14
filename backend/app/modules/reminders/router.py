from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.dependencies import get_current_user, get_study_reminder_service
from app.modules.auth.schemas import UserPublicDTO
from app.modules.reminders.schemas import WeeklyReminderRequest, WeeklyReminderResponseDTO
from app.modules.reminders.service import StudyReminderService

router = APIRouter(prefix="/api/reminders", tags=["reminders"])


@router.post(
    "/{curriculum_id}/weekly",
    response_model=WeeklyReminderResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def create_weekly_study_reminder(
    curriculum_id: str,
    payload: WeeklyReminderRequest,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[StudyReminderService, Depends(get_study_reminder_service)],
) -> WeeklyReminderResponseDTO:
    """Generate a grounded weekly study reminder schedule via StudyReminderAgent."""
    return await service.generate_weekly_reminder(
        user=current_user,
        curriculum_id=curriculum_id,
        payload=payload,
    )

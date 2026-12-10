from app.core.exceptions import ForbiddenError, NotFoundError
from app.modules.auth.schemas import UserPublicDTO
from app.modules.learners.repository import LearnerRepositoryProtocol
from app.modules.learners.schemas import LearnerCreateRequest, LearnerDTO
from app.modules.syllabus.repository import SyllabusRepositoryProtocol


class LearnerService:
    """Manages learner profiles and ownership-scoped retrieval."""

    def __init__(
        self,
        learner_repo: LearnerRepositoryProtocol,
        syllabus_repo: SyllabusRepositoryProtocol,
    ) -> None:
        self._learner_repo = learner_repo
        self._syllabus_repo = syllabus_repo

    async def create_learner(
        self, user: UserPublicDTO, payload: LearnerCreateRequest
    ) -> LearnerDTO:
        syllabus = await self._syllabus_repo.get_syllabus(payload.syllabus_id)
        if syllabus is None:
            raise NotFoundError("Referenced syllabus not found.")
        if syllabus.user_id != user.id and user.role != "teacher":
            raise ForbiddenError("You do not have access to this syllabus.")

        return await self._learner_repo.create_learner(
            user_id=user.id,
            syllabus_id=payload.syllabus_id,
            diagnostic_score=payload.diagnostic_score,
            learning_pace=payload.learning_pace,
        )

    async def get_learner(self, user: UserPublicDTO, learner_id: str) -> LearnerDTO:
        learner = await self._learner_repo.get_learner(learner_id)
        if learner is None:
            raise NotFoundError("Learner profile not found.")
        if learner.user_id != user.id and user.role != "teacher":
            raise ForbiddenError("You do not have access to this learner profile.")
        return learner

from typing import Literal

from pydantic import BaseModel, Field

from app.modules.agents.state import DiagnosticQuestionItem
from app.modules.learners.schemas import (
    AssignmentDTO,
    CurriculumDAGDTO,
    LearnerDTO,
    MisconceptionDTO,
)


class DiagnosticRequest(BaseModel):
    syllabus_id: str


class DiagnosticResponse(BaseModel):
    session_id: str
    syllabus_id: str
    questions: list[DiagnosticQuestionItem]


class DiagnosticAnswerItem(BaseModel):
    question_id: str
    question: str
    answer: str


class GenerateCurriculumRequest(BaseModel):
    syllabus_id: str
    session_id: str | None = None
    diagnostic_answers: list[DiagnosticAnswerItem] = Field(min_length=1)
    diagnostic_mode: Literal["standard", "skip_weak", "skip_intelligent", "skip_no_profile"] = (
        "standard"
    )


class CurriculumDetailDTO(BaseModel):
    dag: CurriculumDAGDTO
    learner: LearnerDTO
    assignments: list[AssignmentDTO]
    misconceptions: list[MisconceptionDTO]
    session_id: str

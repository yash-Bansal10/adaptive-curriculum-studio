from pydantic import BaseModel, Field

from app.modules.learners.schemas import (
    AssignmentDTO,
    AssignmentType,
    AttemptDTO,
    CurriculumDAGDTO,
    DAGNodeDTO,
    MisconceptionDTO,
)


class GenerateAssignmentRequest(BaseModel):
    curriculum_id: str
    node_key: str
    assignment_type: AssignmentType = "conceptual"
    session_id: str | None = None


class SubmitAnswerRequest(BaseModel):
    submitted_answer: str = Field(min_length=1, max_length=20000)
    session_id: str | None = None


class EvaluationSummaryDTO(BaseModel):
    score: float
    passed: bool
    feedback: str
    action: str


class EvaluationResponseDTO(BaseModel):
    attempt: AttemptDTO
    evaluation: EvaluationSummaryDTO
    updated_dag: CurriculumDAGDTO
    injected_remedial_node: DAGNodeDTO | None = None
    remedial_assignment: AssignmentDTO | None = None
    diagnosed_misconception: MisconceptionDTO | None = None

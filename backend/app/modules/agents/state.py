from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field

from app.modules.learners.schemas import AssignmentType, BloomLevel


class DiagnosticQuestionItem(BaseModel):
    id: str
    question: str
    hint: str = ""


class DiagnosticQuizOutput(BaseModel):
    questions: list[DiagnosticQuestionItem] = Field(min_length=3, max_length=3)


class ProfileAssessmentOutput(BaseModel):
    diagnostic_score: float = Field(ge=0.0, le=1.0)
    learning_pace: Literal["slow", "moderate", "fast"]
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)


class PlannedDAGNode(BaseModel):
    node_key: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=255)
    description: str
    bloom_level: BloomLevel
    source_citation: str = ""


class PlannedDAGEdge(BaseModel):
    source_node_key: str
    target_node_key: str


class CurriculumDraftOutput(BaseModel):
    title: str
    nodes: list[PlannedDAGNode] = Field(min_length=1, max_length=8)
    edges: list[PlannedDAGEdge] = Field(default_factory=list)


class CriticAuditOutput(BaseModel):
    approved: bool
    reason: str
    suggested_fix: str = ""


class GeneratedAssignmentOutput(BaseModel):
    assignment_type: AssignmentType
    prompt: str
    rubric: list[str] = Field(min_length=1)
    starter_code: str = ""
    unit_tests: str = ""


class EvaluationDecisionOutput(BaseModel):
    score: float = Field(ge=0.0, le=1.0)
    passed: bool
    feedback: str
    misconception_summary: str = ""
    misconception_root_cause: str = ""
    remedial_node_title: str = ""
    remedial_node_description: str = ""
    remedial_prompt: str = ""
    remedial_rubric: list[str] = Field(default_factory=list)


class WeeklyStudyBlock(BaseModel):
    day: Literal[
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    focus_node_key: str = Field(min_length=1, max_length=64)
    focus_title: str = Field(min_length=2, max_length=255)
    priority: Literal["remedial", "active", "review"]
    duration_minutes: int = Field(ge=15, le=360)
    task_summary: str = Field(min_length=5, max_length=500)
    source_citation: str = ""


class WeeklyStudyReminderOutput(BaseModel):
    weekly_goal: str = Field(min_length=5, max_length=400)
    pace_note: str = Field(min_length=3, max_length=400)
    schedule: list[WeeklyStudyBlock] = Field(min_length=1, max_length=7)
    reminder_tip: str = Field(min_length=3, max_length=300)


class CurriculumGraphState(TypedDict, total=False):
    session_id: str
    syllabus_title: str
    grounded_context: str
    diagnostic_qa: list[dict[str, str]]
    profile: dict[str, Any]
    draft: dict[str, Any]
    previous_draft_summary: str
    critic_feedback: str
    revision: int
    approved: bool
    critic_diffs: list[dict[str, Any]]


class AssignmentGraphState(TypedDict, total=False):
    session_id: str
    node_title: str
    node_description: str
    bloom_level: str
    requested_type: str
    grounded_context: str
    assignment: dict[str, Any]
    previous_assignment_summary: str
    critic_feedback: str
    revision: int
    approved: bool
    critic_diffs: list[dict[str, Any]]


class EvaluationGraphState(TypedDict, total=False):
    session_id: str
    node_key: str
    node_title: str
    assignment_type: str
    prompt: str
    rubric: list[str]
    submitted_answer: str
    sandbox_output: str
    sandbox_passed: bool | None
    grounded_context: str
    evaluation: dict[str, Any]
    action: Literal["inject_remedial", "unlock_next", "continue"]
    remedial_node: dict[str, Any] | None
    remedial_assignment: dict[str, Any] | None


class StudyReminderGraphState(TypedDict, total=False):
    session_id: str
    curriculum_title: str
    student_situation: Literal["weak", "normal", "baseline_fallback"]
    hours_per_week: float
    days_per_week: int
    learner_profile: dict[str, Any]
    dag_nodes: list[dict[str, Any]]
    open_misconceptions: list[str]
    grounded_context: str
    reminder_plan: dict[str, Any]

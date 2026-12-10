from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

BloomLevel = Literal["Remember", "Understand", "Apply", "Analyze", "Evaluate", "Create"]
NodeStatus = Literal["locked", "active", "remedial", "mastered"]
AssignmentType = Literal["conceptual", "scenario", "python_coding"]


class DAGNodeDTO(BaseModel):
    """Curriculum Skill-Tree node representation."""

    node_key: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=255)
    description: str
    bloom_level: BloomLevel
    status: NodeStatus = "locked"
    mastery_score: float = Field(default=0.0, ge=0.0, le=1.0)
    is_remedial: bool = False
    source_citation: str = ""
    order_index: int = 0


class DAGEdgeDTO(BaseModel):
    """Directed prerequisite edge between two Curriculum DAG nodes."""

    source_node_key: str
    target_node_key: str


class CriticDiffDTO(BaseModel):
    """Recorded self-correction diff emitted by PedagogicalCriticAgent."""

    stage: Literal["curriculum", "assignment"]
    revision: int
    rejected_summary: str
    reason: str
    revised_summary: str


class CurriculumDAGDTO(BaseModel):
    """Persisted Curriculum DAG with nodes, edges, and Critic audit log."""

    id: str
    user_id: str
    syllabus_id: str
    learner_id: str
    title: str
    session_id: str = ""
    nodes: list[DAGNodeDTO]
    edges: list[DAGEdgeDTO]
    critic_diffs: list[CriticDiffDTO] = Field(default_factory=list)
    created_at: datetime


class MisconceptionDTO(BaseModel):
    """Diagnosed root-cause misconception tied to a learner & concept node."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    learner_id: str
    curriculum_id: str
    node_key: str
    summary: str
    root_cause: str
    resolved: bool
    created_at: datetime


class LearnerCreateRequest(BaseModel):
    """Payload to create a learner profile for an ingested syllabus."""

    syllabus_id: str
    diagnostic_score: float = Field(default=0.0, ge=0.0, le=1.0)
    learning_pace: Literal["slow", "moderate", "fast"] = "moderate"


class LearnerDTO(BaseModel):
    """Public learner profile with persisted misconceptions."""

    id: str
    user_id: str
    syllabus_id: str
    diagnostic_score: float
    learning_pace: str
    misconceptions: list[MisconceptionDTO] = Field(default_factory=list)
    created_at: datetime


class AssignmentDTO(BaseModel):
    """Generated assignment tied to a curriculum node."""

    id: str
    curriculum_id: str
    node_key: str
    assignment_type: AssignmentType
    prompt: str
    rubric: list[str]
    starter_code: str = ""
    unit_tests: str = ""
    created_at: datetime


class AttemptDTO(BaseModel):
    """Persisted student submission attempt."""

    id: str
    assignment_id: str
    user_id: str
    submitted_answer: str
    score: float
    passed: bool
    feedback: str
    sandbox_output: str = ""
    created_at: datetime


class TelemetryMetricDTO(BaseModel):
    """Persisted telemetry & evaluation event for a session."""

    id: str
    session_id: str
    agent_name: str
    event_type: str
    provider: str
    cached: bool
    latency_ms: int
    details_json: str
    created_at: datetime

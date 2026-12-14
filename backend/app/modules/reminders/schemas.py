from typing import Literal

from pydantic import BaseModel, Field


class WeeklyReminderRequest(BaseModel):
    """Input configuration for generating a weekly study reminder schedule."""

    hours_per_week: float | None = Field(default=None, ge=1.0, le=60.0)
    days_per_week: int | None = Field(default=None, ge=1, le=7)
    session_id: str | None = None


class WeeklyStudyBlockDTO(BaseModel):
    """Single day study reminder block grounded to a DAG node and syllabus source."""

    day: Literal[
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    focus_node_key: str
    focus_title: str
    priority: Literal["remedial", "active", "review"]
    duration_minutes: int
    task_summary: str
    source_citation: str


class WeeklyReminderResponseDTO(BaseModel):
    """Structured weekly study plan returned by StudyReminderAgent."""

    curriculum_id: str
    session_id: str
    agent_name: str = "StudyReminderAgent"
    weekly_goal: str
    pace_note: str
    total_minutes: int
    student_situation: Literal["weak", "normal", "baseline_fallback"]
    profile_mode: Literal["calibrated", "baseline_fallback"]
    completed_assignments: int = 0
    schedule: list[WeeklyStudyBlockDTO]
    reminder_tip: str

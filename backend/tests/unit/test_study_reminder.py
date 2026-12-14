import json
from datetime import UTC, datetime
from typing import Any

import pytest

from app.core.exceptions import DomainValidationError, ExternalServiceError
from app.modules.agents.runner import StructuredAgentRunner
from app.modules.auth.schemas import UserPublicDTO
from app.modules.learners.schemas import (
    AttemptDTO,
    CurriculumDAGDTO,
    DAGEdgeDTO,
    DAGNodeDTO,
    LearnerDTO,
    MisconceptionDTO,
    TelemetryMetricDTO,
)
from app.modules.reminders.schemas import WeeklyReminderRequest
from app.modules.reminders.service import StudyReminderService
from app.modules.telemetry.service import TelemetryService
from app.providers.llm.base import LLMResponse
from app.providers.llm.router import FailoverCachedLLMRouter
from app.providers.vector_store import ChunkHit


class _RawSequenceLLM:
    def __init__(self, outputs: list[str], fail_all: bool = False) -> None:
        self._outputs = outputs
        self._fail_all = fail_all
        self.calls = 0

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> LLMResponse:
        if self._fail_all:
            raise ExternalServiceError("Provider down")
        content = self._outputs[min(self.calls, len(self._outputs) - 1)]
        self.calls += 1
        return LLMResponse(
            content=content,
            provider="mock",
            model="mock-v1",
            cached=False,
            latency_ms=4,
        )


class _MemMetricRepo:
    def __init__(self) -> None:
        self.metrics: list[TelemetryMetricDTO] = []

    async def get_cached_response(self, prompt_hash: str) -> None:
        return None

    async def put_cached_response(
        self, prompt_hash: str, provider: str, model: str, response_json: str
    ) -> None:
        return None

    async def record_metric(
        self,
        session_id: str,
        agent_name: str,
        event_type: str,
        provider: str = "",
        cached: bool = False,
        latency_ms: int = 0,
        details_json: str = "{}",
    ) -> TelemetryMetricDTO:
        dto = TelemetryMetricDTO(
            id=f"m-{len(self.metrics) + 1}",
            session_id=session_id,
            agent_name=agent_name,
            event_type=event_type,
            provider=provider,
            cached=cached,
            latency_ms=latency_ms,
            details_json=details_json,
            created_at=datetime.now(UTC),
        )
        self.metrics.append(dto)
        return dto

    async def get_session_metrics(self, session_id: str) -> list[TelemetryMetricDTO]:
        return [m for m in self.metrics if m.session_id == session_id]


class _FakeSyllabusRepo:
    def __init__(self, chunks: list[ChunkHit]) -> None:
        self._chunks = chunks

    async def create_syllabus(self, **kwargs: Any) -> Any:
        raise NotImplementedError

    async def get_syllabus(self, syllabus_id: str) -> Any:
        return None

    async def list_by_user(self, user_id: str) -> list[Any]:
        return []

    async def search_chunks(
        self, syllabus_id: str, query: str, top_k: int = 4, strategy: str = "contextual_bm25"
    ) -> list[ChunkHit]:
        return self._chunks[:top_k]

    async def list_chunks(self, syllabus_id: str) -> list[ChunkHit]:
        return self._chunks

    async def replace_chunks(self, syllabus_id: str, chunks: list[Any]) -> Any:
        raise NotImplementedError


class _FakeLearnerRepo:
    def __init__(
        self, learner: LearnerDTO | None, misconceptions: list[MisconceptionDTO] | None = None
    ) -> None:
        self._learner = learner
        self._misconceptions = misconceptions or []

    async def create_learner(self, **kwargs: Any) -> LearnerDTO:
        raise NotImplementedError

    async def get_learner(self, learner_id: str) -> LearnerDTO | None:
        return self._learner

    async def update_learner_profile(
        self, learner_id: str, diagnostic_score: float, learning_pace: str
    ) -> LearnerDTO | None:
        return self._learner

    async def log_misconception(self, **kwargs: Any) -> MisconceptionDTO:
        raise NotImplementedError

    async def list_misconceptions(self, curriculum_id: str) -> list[MisconceptionDTO]:
        return self._misconceptions


class _FakeAssignmentRepo:
    def __init__(self, attempts: list[AttemptDTO] | None = None) -> None:
        self._attempts = attempts or []

    async def save_assignment(self, **kwargs: Any) -> Any:
        raise NotImplementedError

    async def get_assignment(self, assignment_id: str) -> Any:
        return None

    async def list_by_curriculum(self, curriculum_id: str) -> list[Any]:
        return []

    async def list_by_node(self, curriculum_id: str, node_key: str) -> list[Any]:
        return []

    async def record_attempt(self, **kwargs: Any) -> AttemptDTO:
        raise NotImplementedError

    async def list_attempts_for_curriculum(self, curriculum_id: str) -> list[AttemptDTO]:
        return self._attempts


class _FakeDAGRepo:
    def __init__(self, dag: CurriculumDAGDTO | None) -> None:
        self._dag = dag

    async def save_dag(self, **kwargs: Any) -> CurriculumDAGDTO:
        raise NotImplementedError

    async def get_dag(self, curriculum_id: str) -> CurriculumDAGDTO | None:
        return self._dag

    async def list_dags_by_user(self, user_id: str) -> list[CurriculumDAGDTO]:
        return []

    async def update_node_status(self, **kwargs: Any) -> CurriculumDAGDTO:
        raise NotImplementedError

    async def insert_remedial_node(self, **kwargs: Any) -> CurriculumDAGDTO:
        raise NotImplementedError


def _sample_user() -> UserPublicDTO:
    return UserPublicDTO(
        id="u-1",
        email="student@kiet.edu",
        full_name="Student",
        role="student",
        created_at=datetime.now(UTC),
    )


def _sample_attempt(score: float = 0.4) -> AttemptDTO:
    return AttemptDTO(
        id="att-1",
        assignment_id="asg-1",
        user_id="u-1",
        submitted_answer="My answer",
        score=score,
        passed=score >= 0.5,
        feedback="Reviewed",
        sandbox_output="",
        created_at=datetime.now(UTC),
    )


def _sample_dag(remedial: bool = True) -> CurriculumDAGDTO:
    nodes = (
        [
            DAGNodeDTO(
                node_key="n1_rem",
                title="TCP Windowing Remedial",
                description="Review sliding window acks.",
                bloom_level="Understand",
                status="remedial",
                mastery_score=0.35,
                is_remedial=True,
                source_citation="Page 2",
                order_index=0,
            ),
            DAGNodeDTO(
                node_key="n2",
                title="UDP Datagram Header",
                description="Compare UDP vs TCP headers.",
                bloom_level="Apply",
                status="active",
                mastery_score=0.0,
                is_remedial=False,
                source_citation="Page 4",
                order_index=1,
            ),
        ]
        if remedial
        else [
            DAGNodeDTO(
                node_key="n1",
                title="TCP Sliding Window",
                description="Flow control fundamentals.",
                bloom_level="Understand",
                status="mastered",
                mastery_score=0.9,
                is_remedial=False,
                source_citation="Page 2",
                order_index=0,
            ),
            DAGNodeDTO(
                node_key="n2",
                title="UDP Datagram Header",
                description="Compare UDP vs TCP headers.",
                bloom_level="Apply",
                status="active",
                mastery_score=0.0,
                is_remedial=False,
                source_citation="Page 4",
                order_index=1,
            ),
        ]
    )
    return CurriculumDAGDTO(
        id="dag-1",
        user_id="u-1",
        syllabus_id="syl-1",
        learner_id="lrn-1",
        title="Computer Networks",
        session_id="sess-1",
        critic_diffs=[],
        created_at=datetime.now(UTC),
        nodes=nodes,
        edges=[DAGEdgeDTO(source_node_key=nodes[0].node_key, target_node_key="n2")],
    )


def _sample_chunks() -> list[ChunkHit]:
    return [
        ChunkHit(
            chunk_id="syl-1:0",
            syllabus_id="syl-1",
            page_or_section="Page 2",
            text="[Course: Networks | Page 2] TCP uses sliding windows for flow control.",
            score=1.4,
        ),
        ChunkHit(
            chunk_id="syl-1:1",
            syllabus_id="syl-1",
            page_or_section="Page 4",
            text="[Course: Networks | Page 4] UDP offers minimal connectionless headers.",
            score=1.1,
        ),
    ]


async def test_study_reminder_normal_grounded_schedule() -> None:
    metric_repo = _MemMetricRepo()
    telemetry = TelemetryService(metric_repo=metric_repo)
    valid_payload = json.dumps(
        {
            "weekly_goal": "Close TCP windowing gap and master UDP framing.",
            "pace_note": "Calibrated for moderate pace across 2 days.",
            "schedule": [
                {
                    "day": "Monday",
                    "focus_node_key": "n1_rem",
                    "focus_title": "TCP Windowing Remedial",
                    "priority": "remedial",
                    "duration_minutes": 45,
                    "task_summary": "Trace sliding window acknowledgments from Page 2.",
                    "source_citation": "Page 2",
                },
                {
                    "day": "Wednesday",
                    "focus_node_key": "hallucinated_key",
                    "focus_title": "Invented Quantum Module",
                    "priority": "active",
                    "duration_minutes": 60,
                    "task_summary": "Practice UDP header fields from uploaded notes.",
                    "source_citation": "",
                },
            ],
            "reminder_tip": "Review Page 2 before Wednesday's UDP session.",
        }
    )
    runner = StructuredAgentRunner(
        llm=FailoverCachedLLMRouter(providers=[("mock", _RawSequenceLLM([valid_payload]))]),
        telemetry=telemetry,
    )
    svc = StudyReminderService(
        syllabus_repo=_FakeSyllabusRepo(_sample_chunks()),
        learner_repo=_FakeLearnerRepo(
            LearnerDTO(
                id="lrn-1",
                user_id="u-1",
                syllabus_id="syl-1",
                diagnostic_score=0.6,
                learning_pace="moderate",
                misconceptions=[],
                created_at=datetime.now(UTC),
            ),
            misconceptions=[
                MisconceptionDTO(
                    id="mis-1",
                    learner_id="lrn-1",
                    curriculum_id="dag-1",
                    node_key="n1_rem",
                    summary="Confused sliding window acks",
                    root_cause="Assumed cumulative acks match stop-and-wait",
                    resolved=False,
                    created_at=datetime.now(UTC),
                )
            ],
        ),
        dag_repo=_FakeDAGRepo(_sample_dag()),
        runner=runner,
        telemetry=telemetry,
        assignment_repo=_FakeAssignmentRepo([_sample_attempt(score=0.35)]),
    )

    res = await svc.generate_weekly_reminder(
        user=_sample_user(),
        curriculum_id="dag-1",
        payload=WeeklyReminderRequest(),
    )

    assert res.agent_name == "StudyReminderAgent"
    assert res.student_situation == "weak"
    assert res.profile_mode == "calibrated"
    assert res.completed_assignments == 1
    # Weak student duration clamped to [60, 120] min/session even if LLM suggests 45
    assert res.schedule[0].duration_minutes == 60
    assert res.schedule[1].duration_minutes == 60
    assert res.total_minutes == 120
    assert len(res.schedule) == 2
    assert res.schedule[0].focus_node_key == "n1_rem"
    # Unknown LLM node_key must anchor to a valid DAG node & never keep invented title
    assert res.schedule[1].focus_node_key == "n1_rem"
    assert res.schedule[1].focus_title == "TCP Windowing Remedial"
    assert res.schedule[1].source_citation == "Page 2"
    assert any(m.event_type == "study_reminder_generated" for m in metric_repo.metrics)


async def test_study_reminder_normal_student_gets_lighter_schedule() -> None:
    metric_repo = _MemMetricRepo()
    telemetry = TelemetryService(metric_repo=metric_repo)
    heavy_llm_payload = json.dumps(
        {
            "weekly_goal": "Advance smoothly into UDP headers.",
            "pace_note": "Lighter cadence for on-track student.",
            "schedule": [
                {
                    "day": "Monday",
                    "focus_node_key": "n2",
                    "focus_title": "UDP Datagram Header",
                    "priority": "active",
                    "duration_minutes": 120,
                    "task_summary": "Practice UDP header fields from Page 4.",
                    "source_citation": "Page 4",
                }
            ],
            "reminder_tip": "Keep sessions short and consistent.",
        }
    )
    runner = StructuredAgentRunner(
        llm=FailoverCachedLLMRouter(providers=[("mock", _RawSequenceLLM([heavy_llm_payload]))]),
        telemetry=telemetry,
    )
    svc = StudyReminderService(
        syllabus_repo=_FakeSyllabusRepo(_sample_chunks()),
        learner_repo=_FakeLearnerRepo(
            LearnerDTO(
                id="lrn-1",
                user_id="u-1",
                syllabus_id="syl-1",
                diagnostic_score=0.9,
                learning_pace="accelerated",
                misconceptions=[],
                created_at=datetime.now(UTC),
            ),
            misconceptions=[],
        ),
        dag_repo=_FakeDAGRepo(_sample_dag(remedial=False)),
        runner=runner,
        telemetry=telemetry,
        assignment_repo=_FakeAssignmentRepo([_sample_attempt(score=0.9)]),
    )

    res = await svc.generate_weekly_reminder(
        user=_sample_user(),
        curriculum_id="dag-1",
        payload=WeeklyReminderRequest(),
    )

    assert res.student_situation == "normal"
    assert res.profile_mode == "calibrated"
    # Normal student duration clamped down to <= 55 min even if LLM outputs 120
    assert res.schedule[0].duration_minutes == 55


async def test_study_reminder_works_immediately_after_diagnostic_without_attempts() -> None:
    metric_repo = _MemMetricRepo()
    telemetry = TelemetryService(metric_repo=metric_repo)
    llm_payload = json.dumps(
        {
            "weekly_goal": "Advance through UDP headers smoothly.",
            "pace_note": "Lighter cadence calibrated from intelligent diagnostic skip.",
            "schedule": [
                {
                    "day": "Monday",
                    "focus_node_key": "n2",
                    "focus_title": "UDP Datagram Header",
                    "priority": "active",
                    "duration_minutes": 90,
                    "task_summary": "Compare UDP vs TCP header overhead from Page 4.",
                    "source_citation": "Page 4",
                }
            ],
            "reminder_tip": "Keep sessions short and focused.",
        }
    )
    runner = StructuredAgentRunner(
        llm=FailoverCachedLLMRouter(providers=[("mock", _RawSequenceLLM([llm_payload]))]),
        telemetry=telemetry,
    )
    dag = _sample_dag(remedial=False)
    dag.nodes[0].status = "active"
    dag.nodes[0].mastery_score = 0.0
    svc = StudyReminderService(
        syllabus_repo=_FakeSyllabusRepo(_sample_chunks()),
        learner_repo=_FakeLearnerRepo(
            LearnerDTO(
                id="lrn-1",
                user_id="u-1",
                syllabus_id="syl-1",
                diagnostic_score=0.9,
                learning_pace="accelerated",
                misconceptions=[],
                created_at=datetime.now(UTC),
            )
        ),
        dag_repo=_FakeDAGRepo(dag),
        runner=runner,
        telemetry=telemetry,
        assignment_repo=_FakeAssignmentRepo(attempts=[]),
    )

    res = await svc.generate_weekly_reminder(
        user=_sample_user(),
        curriculum_id="dag-1",
        payload=WeeklyReminderRequest(),
    )
    assert res.completed_assignments == 0
    assert res.student_situation == "normal"
    assert res.profile_mode == "calibrated"
    assert res.schedule[0].duration_minutes == 55


async def test_study_reminder_fails_when_profile_missing_and_no_progress() -> None:
    llm = _RawSequenceLLM(["{}"])
    telemetry = TelemetryService(metric_repo=_MemMetricRepo())
    runner = StructuredAgentRunner(
        llm=FailoverCachedLLMRouter(providers=[("mock", llm)]),
        telemetry=telemetry,
    )
    dag = _sample_dag(remedial=False)
    dag.nodes[0].status = "active"
    dag.nodes[0].mastery_score = 0.0
    svc = StudyReminderService(
        syllabus_repo=_FakeSyllabusRepo(_sample_chunks()),
        learner_repo=_FakeLearnerRepo(
            LearnerDTO(
                id="lrn-empty",
                user_id="u-1",
                syllabus_id="syl-1",
                diagnostic_score=0.0,
                learning_pace="",
                misconceptions=[],
                created_at=datetime.now(UTC),
            )
        ),
        dag_repo=_FakeDAGRepo(dag),
        runner=runner,
        telemetry=telemetry,
        assignment_repo=_FakeAssignmentRepo(attempts=[]),
    )

    with pytest.raises(DomainValidationError) as exc:
        await svc.generate_weekly_reminder(
            user=_sample_user(),
            curriculum_id="dag-1",
            payload=WeeklyReminderRequest(),
        )
    assert "Missing student profile data" in exc.value.message
    assert llm.calls == 0


async def test_study_reminder_rejects_missing_pdf_chunks_without_calling_llm() -> None:
    llm = _RawSequenceLLM(["{}"])
    telemetry = TelemetryService(metric_repo=_MemMetricRepo())
    runner = StructuredAgentRunner(
        llm=FailoverCachedLLMRouter(providers=[("mock", llm)]),
        telemetry=telemetry,
    )
    svc = StudyReminderService(
        syllabus_repo=_FakeSyllabusRepo(chunks=[]),
        learner_repo=_FakeLearnerRepo(None),
        dag_repo=_FakeDAGRepo(_sample_dag()),
        runner=runner,
        telemetry=telemetry,
    )

    with pytest.raises(DomainValidationError) as exc:
        await svc.generate_weekly_reminder(
            user=_sample_user(),
            curriculum_id="dag-1",
            payload=WeeklyReminderRequest(),
        )
    assert "no uploaded PDF or syllabus chunks" in exc.value.message
    assert llm.calls == 0


async def test_study_reminder_handles_weak_profile_and_schema_retry() -> None:
    telemetry = TelemetryService(metric_repo=_MemMetricRepo())
    bad_then_good = _RawSequenceLLM(
        [
            '{"wrong_key": true}',
            json.dumps(
                {
                    "weekly_goal": "Build baseline understanding from uploaded syllabus.",
                    "pace_note": "Gentle 30-min block for weak diagnostic baseline.",
                    "schedule": [
                        {
                            "day": "Tuesday",
                            "focus_node_key": "n2",
                            "focus_title": "UDP Datagram Header",
                            "priority": "active",
                            "duration_minutes": 30,
                            "task_summary": "Read Page 4 UDP summary.",
                            "source_citation": "Page 4",
                        }
                    ],
                    "reminder_tip": "Attempt one conceptual quiz after reading.",
                }
            ),
        ]
    )
    runner = StructuredAgentRunner(
        llm=FailoverCachedLLMRouter(providers=[("mock", bad_then_good)]),
        telemetry=telemetry,
    )
    svc = StudyReminderService(
        syllabus_repo=_FakeSyllabusRepo(_sample_chunks()),
        learner_repo=_FakeLearnerRepo(None),
        dag_repo=_FakeDAGRepo(_sample_dag()),
        runner=runner,
        telemetry=telemetry,
    )

    res = await svc.generate_weekly_reminder(
        user=_sample_user(),
        curriculum_id="dag-1",
        payload=WeeklyReminderRequest(),
    )

    assert bad_then_good.calls == 2
    assert res.student_situation == "weak"
    assert res.profile_mode == "baseline_fallback"
    assert res.schedule[0].duration_minutes == 60
    assert res.schedule[0].focus_node_key == "n2"


async def test_study_reminder_raises_on_persistent_wrong_llm_output() -> None:
    telemetry = TelemetryService(metric_repo=_MemMetricRepo())
    always_bad = _RawSequenceLLM(["not-json", "{invalid}"])
    runner = StructuredAgentRunner(
        llm=FailoverCachedLLMRouter(providers=[("mock", always_bad)]),
        telemetry=telemetry,
    )
    svc = StudyReminderService(
        syllabus_repo=_FakeSyllabusRepo(_sample_chunks()),
        learner_repo=_FakeLearnerRepo(None),
        dag_repo=_FakeDAGRepo(_sample_dag()),
        runner=runner,
        telemetry=telemetry,
    )

    with pytest.raises(ExternalServiceError):
        await svc.generate_weekly_reminder(
            user=_sample_user(),
            curriculum_id="dag-1",
            payload=WeeklyReminderRequest(),
        )
    assert always_bad.calls == 2

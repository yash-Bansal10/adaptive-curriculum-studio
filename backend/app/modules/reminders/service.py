from typing import Literal

from app.core.exceptions import DomainValidationError, ForbiddenError, NotFoundError
from app.modules.agents.graph import build_study_reminder_graph
from app.modules.agents.runner import StructuredAgentRunner
from app.modules.auth.schemas import UserPublicDTO
from app.modules.learners.repository import (
    AssignmentRepositoryProtocol,
    CurriculumDAGRepositoryProtocol,
    LearnerRepositoryProtocol,
)
from app.modules.learners.schemas import CurriculumDAGDTO
from app.modules.reminders.schemas import (
    WeeklyReminderRequest,
    WeeklyReminderResponseDTO,
    WeeklyStudyBlockDTO,
)
from app.modules.syllabus.repository import SyllabusRepositoryProtocol
from app.modules.telemetry.service import TelemetryService


class StudyReminderService:
    """Independent service orchestrating StudyReminderAgent without touching curriculum planning."""

    def __init__(
        self,
        syllabus_repo: SyllabusRepositoryProtocol,
        learner_repo: LearnerRepositoryProtocol,
        dag_repo: CurriculumDAGRepositoryProtocol,
        runner: StructuredAgentRunner,
        telemetry: TelemetryService,
        assignment_repo: AssignmentRepositoryProtocol | None = None,
    ) -> None:
        self._syllabus_repo = syllabus_repo
        self._learner_repo = learner_repo
        self._dag_repo = dag_repo
        self._assignment_repo = assignment_repo
        self._runner = runner
        self._telemetry = telemetry

    async def _require_owned_dag(self, user: UserPublicDTO, curriculum_id: str) -> CurriculumDAGDTO:
        dag = await self._dag_repo.get_dag(curriculum_id)
        if dag is None:
            raise NotFoundError("Curriculum not found.")
        if dag.user_id != user.id and user.role != "teacher":
            raise ForbiddenError("You do not have access to this curriculum.")
        return dag

    async def _load_grounded_syllabus(
        self, syllabus_id: str, focus_query: str
    ) -> str:
        all_chunks = await self._syllabus_repo.list_chunks(syllabus_id)
        if not all_chunks:
            raise DomainValidationError(
                "Cannot generate a weekly study schedule because no uploaded PDF or "
                "syllabus chunks exist for this curriculum."
            )
        hits = await self._syllabus_repo.search_chunks(
            syllabus_id, query=focus_query, top_k=6
        )
        selected = hits if hits else all_chunks[:6]
        return "\n".join(f"[{c.page_or_section}] {c.text}" for c in selected[:6])

    async def generate_weekly_reminder(
        self,
        user: UserPublicDTO,
        curriculum_id: str,
        payload: WeeklyReminderRequest,
    ) -> WeeklyReminderResponseDTO:
        dag = await self._require_owned_dag(user, curriculum_id)
        if not dag.nodes:
            raise DomainValidationError("Curriculum has no learning modules to schedule.")

        priority_nodes = sorted(
            dag.nodes,
            key=lambda n: (
                0 if n.status == "remedial" else 1 if n.status == "active" else 2,
                n.order_index,
            ),
        )
        focus_query = " ".join(n.title for n in priority_nodes[:3]) or dag.title
        grounded_context = await self._load_grounded_syllabus(dag.syllabus_id, focus_query)

        misconceptions = await self._learner_repo.list_misconceptions(dag.id)
        open_gaps = [
            f"{m.summary} ({m.root_cause})".strip()
            for m in misconceptions
            if not m.resolved
        ]
        attempts = (
            await self._assignment_repo.list_attempts_for_curriculum(dag.id)
            if self._assignment_repo is not None
            else []
        )

        learner = await self._learner_repo.get_learner(dag.learner_id)
        has_missing_profile = (
            learner is None
            or not learner.learning_pace.strip()
            or learner.diagnostic_score <= 0.0
        )
        latest_score = (
            attempts[0].score
            if attempts
            else (learner.diagnostic_score if learner is not None else 0.0)
        )
        has_remedial_or_gaps = bool(open_gaps) or any(
            n.status == "remedial" for n in dag.nodes
        )

        if has_missing_profile and not has_remedial_or_gaps and latest_score <= 0.0:
            raise DomainValidationError(
                "Missing student profile data: LearnerProfilerAgent did not receive "
                "capability metrics, so StudyReminderAgent cannot generate a schedule."
            )

        student_situation: Literal["weak", "normal", "baseline_fallback"]
        if (
            has_remedial_or_gaps
            or latest_score < 0.50
            or (learner is not None and learner.diagnostic_score < 0.50)
            or (learner is not None and learner.learning_pace == "intensive")
        ):
            student_situation = "weak"
            profile_mode = "baseline_fallback" if has_missing_profile else "calibrated"
            auto_days, auto_hours = 6, 7.5
        else:
            student_situation = "normal"
            profile_mode = "baseline_fallback" if has_missing_profile else "calibrated"
            auto_days, auto_hours = 3, 2.5

        target_days = payload.days_per_week if payload.days_per_week is not None else auto_days
        target_hours = payload.hours_per_week if payload.hours_per_week is not None else auto_hours
        learner_profile = {
            "diagnostic_score": learner.diagnostic_score if learner else latest_score,
            "learning_pace": (
                learner.learning_pace
                if learner and learner.learning_pace.strip()
                else ("intensive" if student_situation == "weak" else "moderate")
            ),
            "latest_assignment_score": round(latest_score, 3),
            "completed_assignments": len(attempts),
            "student_situation": student_situation,
            "profile_mode": profile_mode,
        }
        session_id = payload.session_id or dag.session_id or dag.id

        graph = build_study_reminder_graph(runner=self._runner, telemetry=self._telemetry)
        final_state = await graph.ainvoke(
            {
                "session_id": session_id,
                "curriculum_title": dag.title,
                "student_situation": student_situation,
                "hours_per_week": target_hours,
                "days_per_week": target_days,
                "learner_profile": learner_profile,
                "dag_nodes": [
                    {
                        "node_key": n.node_key,
                        "title": n.title,
                        "bloom_level": n.bloom_level,
                        "status": n.status,
                        "mastery_score": n.mastery_score,
                        "source_citation": n.source_citation,
                    }
                    for n in priority_nodes
                ],
                "open_misconceptions": open_gaps,
                "grounded_context": grounded_context,
            }
        )

        plan = final_state["reminder_plan"]
        blocks = [WeeklyStudyBlockDTO(**item) for item in plan["schedule"]]
        total_minutes = sum(b.duration_minutes for b in blocks)

        return WeeklyReminderResponseDTO(
            curriculum_id=dag.id,
            session_id=session_id,
            weekly_goal=plan["weekly_goal"],
            pace_note=plan["pace_note"],
            total_minutes=total_minutes,
            student_situation=student_situation,
            profile_mode=profile_mode,
            completed_assignments=len(attempts),
            schedule=blocks,
            reminder_tip=plan["reminder_tip"],
        )

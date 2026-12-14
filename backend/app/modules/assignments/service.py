from uuid import uuid4

from app.core.exceptions import ForbiddenError, NotFoundError
from app.modules.agents.graph import build_assignment_graph, build_evaluation_graph
from app.modules.agents.runner import StructuredAgentRunner
from app.modules.assignments.schemas import (
    EvaluationResponseDTO,
    EvaluationSummaryDTO,
    GenerateAssignmentRequest,
    SubmitAnswerRequest,
)
from app.modules.auth.schemas import UserPublicDTO
from app.modules.learners.repository import (
    AssignmentRepositoryProtocol,
    CurriculumDAGRepositoryProtocol,
    LearnerRepositoryProtocol,
)
from app.modules.learners.schemas import (
    AssignmentDTO,
    CurriculumDAGDTO,
    DAGNodeDTO,
    MisconceptionDTO,
)
from app.modules.syllabus.repository import SyllabusRepositoryProtocol
from app.modules.telemetry.service import TelemetryService
from app.providers.sandbox.python_runner import SandboxRunnerProtocol


class AssignmentService:
    """Orchestrates Critic-verified assignment generation, sandbox execution, and DAG adaptation."""

    def __init__(
        self,
        syllabus_repo: SyllabusRepositoryProtocol,
        learner_repo: LearnerRepositoryProtocol,
        dag_repo: CurriculumDAGRepositoryProtocol,
        assignment_repo: AssignmentRepositoryProtocol,
        runner: StructuredAgentRunner,
        telemetry: TelemetryService,
        sandbox: SandboxRunnerProtocol,
    ) -> None:
        self._syllabus_repo = syllabus_repo
        self._learner_repo = learner_repo
        self._dag_repo = dag_repo
        self._assignment_repo = assignment_repo
        self._runner = runner
        self._telemetry = telemetry
        self._sandbox = sandbox

    async def _require_owned_dag(self, user: UserPublicDTO, curriculum_id: str) -> CurriculumDAGDTO:
        dag = await self._dag_repo.get_dag(curriculum_id)
        if dag is None:
            raise NotFoundError("Curriculum not found.")
        if dag.user_id != user.id and user.role != "teacher":
            raise ForbiddenError("You do not have access to this curriculum.")
        return dag

    async def _get_node_context(self, syllabus_id: str, query: str) -> str:
        hits = await self._syllabus_repo.search_chunks(syllabus_id, query=query, top_k=4)
        if not hits:
            hits = await self._syllabus_repo.list_chunks(syllabus_id)
        return "\n".join(f"[{h.page_or_section}] {h.text}" for h in hits[:4])

    async def generate_assignment(
        self, user: UserPublicDTO, payload: GenerateAssignmentRequest
    ) -> AssignmentDTO:
        dag = await self._require_owned_dag(user, payload.curriculum_id)
        node = next((n for n in dag.nodes if n.node_key == payload.node_key), None)
        if node is None:
            raise NotFoundError(f"DAG node '{payload.node_key}' not found.")

        session_id = payload.session_id or dag.id
        context = await self._get_node_context(dag.syllabus_id, f"{node.title} {node.description}")
        graph = build_assignment_graph(runner=self._runner, telemetry=self._telemetry)
        final_state = await graph.ainvoke(
            {
                "session_id": session_id,
                "node_title": node.title,
                "node_description": node.description,
                "bloom_level": node.bloom_level,
                "requested_type": payload.assignment_type,
                "grounded_context": context,
                "revision": 0,
                "critic_diffs": [],
            }
        )
        asg = final_state["assignment"]
        return await self._assignment_repo.save_assignment(
            curriculum_id=dag.id,
            node_key=node.node_key,
            assignment_type=asg["assignment_type"],
            prompt=asg["prompt"],
            rubric=asg["rubric"],
            starter_code=asg.get("starter_code", ""),
            unit_tests=asg.get("unit_tests", ""),
        )

    async def submit_answer(
        self,
        user: UserPublicDTO,
        assignment_id: str,
        payload: SubmitAnswerRequest,
    ) -> EvaluationResponseDTO:
        assignment = await self._assignment_repo.get_assignment(assignment_id)
        if assignment is None:
            raise NotFoundError("Assignment not found.")

        dag = await self._require_owned_dag(user, assignment.curriculum_id)
        node = next((n for n in dag.nodes if n.node_key == assignment.node_key), None)
        if node is None:
            raise NotFoundError("Associated DAG node not found.")

        session_id = payload.session_id or dag.id or str(uuid4())
        sandbox_output = ""
        sandbox_passed: bool | None = None

        if assignment.assignment_type == "python_coding" and assignment.unit_tests.strip():
            sb_res = self._sandbox.run(
                code=payload.submitted_answer,
                unit_tests=assignment.unit_tests,
            )
            sandbox_passed = sb_res.passed
            if sb_res.blocked_reason:
                sandbox_output = f"BLOCKED: {sb_res.blocked_reason}"
            elif sb_res.timed_out:
                sandbox_output = f"TIMEOUT: {sb_res.stderr}"
            else:
                sandbox_output = (
                    f"passed={sb_res.passed}, exit={sb_res.exit_code}\n"
                    f"stdout: {sb_res.stdout}\nstderr: {sb_res.stderr}"
                ).strip()

        context = await self._get_node_context(dag.syllabus_id, f"{node.title} {node.description}")
        eval_graph = build_evaluation_graph(runner=self._runner, telemetry=self._telemetry)
        final_state = await eval_graph.ainvoke(
            {
                "session_id": session_id,
                "node_key": node.node_key,
                "node_title": node.title,
                "assignment_type": assignment.assignment_type,
                "prompt": assignment.prompt,
                "rubric": assignment.rubric,
                "submitted_answer": payload.submitted_answer,
                "sandbox_output": sandbox_output,
                "sandbox_passed": sandbox_passed,
                "grounded_context": context,
            }
        )

        ev = final_state["evaluation"]
        score = float(ev["score"])
        passed = bool(ev["passed"])
        feedback = str(ev["feedback"])
        action = str(final_state["action"])

        attempt = await self._assignment_repo.record_attempt(
            assignment_id=assignment.id,
            user_id=user.id,
            submitted_answer=payload.submitted_answer,
            score=score,
            passed=passed,
            feedback=feedback,
            sandbox_output=sandbox_output,
        )

        injected_node: DAGNodeDTO | None = None
        remedial_asg: AssignmentDTO | None = None
        misconception: MisconceptionDTO | None = None

        if action == "inject_remedial" and final_state.get("remedial_node"):
            updated_dag = await self._dag_repo.update_node_status(
                curriculum_id=dag.id,
                node_key=node.node_key,
                status="active",
                mastery_score=score,
            )
            summary = ev.get("misconception_summary") or f"Gap identified in {node.title}"
            root_cause = ev.get("misconception_root_cause") or feedback
            misconception = await self._learner_repo.log_misconception(
                learner_id=dag.learner_id,
                curriculum_id=dag.id,
                node_key=node.node_key,
                summary=summary,
                root_cause=root_cause,
            )

            existing_keys = {n.node_key for n in updated_dag.nodes}
            base_rem_key = str(final_state["remedial_node"]["node_key"])
            rem_key = base_rem_key
            suffix = 2
            while rem_key in existing_keys:
                rem_key = f"{base_rem_key}_{suffix}"
                suffix += 1

            rem_raw = final_state["remedial_node"]
            injected_node = DAGNodeDTO(
                node_key=rem_key,
                title=rem_raw["title"],
                description=rem_raw["description"],
                bloom_level=rem_raw["bloom_level"],
                status="remedial",
                mastery_score=0.0,
                is_remedial=True,
                source_citation=rem_raw.get("source_citation", "Adaptive Remediation"),
                order_index=len(updated_dag.nodes),
            )
            updated_dag = await self._dag_repo.insert_remedial_node(
                curriculum_id=dag.id,
                after_node_key=node.node_key,
                remedial_node=injected_node,
            )

            rem_asg_raw = final_state.get("remedial_assignment") or {}
            remedial_asg = await self._assignment_repo.save_assignment(
                curriculum_id=dag.id,
                node_key=rem_key,
                assignment_type="conceptual",
                prompt=rem_asg_raw.get("prompt")
                or f"Explain the core principle of {node.title} clearly.",
                rubric=rem_asg_raw.get("rubric") or ["Explains core concept accurately"],
            )
        elif action == "unlock_next":
            updated_dag = await self._dag_repo.update_node_status(
                curriculum_id=dag.id,
                node_key=node.node_key,
                status="mastered",
                mastery_score=score,
            )
            updated_dag = await self._unlock_ready_dependents(updated_dag)
        else:
            new_status = "remedial" if node.is_remedial else "active"
            updated_dag = await self._dag_repo.update_node_status(
                curriculum_id=dag.id,
                node_key=node.node_key,
                status=new_status,
                mastery_score=score,
            )

        await self._sync_profiler_after_attempt(
            dag_id=dag.id,
            learner_id=dag.learner_id,
            session_id=session_id,
            latest_score=score,
            action=action,
        )

        return EvaluationResponseDTO(
            attempt=attempt,
            evaluation=EvaluationSummaryDTO(
                score=score,
                passed=passed,
                feedback=feedback,
                action=action,
            ),
            updated_dag=updated_dag,
            injected_remedial_node=injected_node,
            remedial_assignment=remedial_asg,
            diagnosed_misconception=misconception,
        )

    async def _sync_profiler_after_attempt(
        self,
        *,
        dag_id: str,
        learner_id: str,
        session_id: str,
        latest_score: float,
        action: str,
    ) -> None:
        """Update LearnerProfilerAgent state from evaluated assignment attempts."""
        attempts = await self._assignment_repo.list_attempts_for_curriculum(dag_id)
        avg_score = (
            sum(a.score for a in attempts) / len(attempts) if attempts else latest_score
        )
        if avg_score < 0.50 or action == "inject_remedial":
            pace = "intensive"
        elif avg_score >= 0.85:
            pace = "accelerated"
        else:
            pace = "moderate"

        await self._learner_repo.update_learner_profile(
            learner_id=learner_id,
            diagnostic_score=avg_score,
            learning_pace=pace,
        )
        await self._telemetry.emit(
            session_id=session_id,
            agent_name="LearnerProfilerAgent",
            event_type="profile_updated_from_assignment",
            details={
                "diagnostic_score": round(avg_score, 3),
                "learning_pace": pace,
                "attempts_count": len(attempts) or 1,
            },
        )

    async def _unlock_ready_dependents(self, dag: CurriculumDAGDTO) -> CurriculumDAGDTO:
        node_map = {n.node_key: n for n in dag.nodes}
        for node in dag.nodes:
            if node.status != "locked":
                continue
            prereqs = [
                e.source_node_key for e in dag.edges if e.target_node_key == node.node_key
            ]
            if prereqs and all(node_map[p].status == "mastered" for p in prereqs):
                dag = await self._dag_repo.update_node_status(
                    curriculum_id=dag.id,
                    node_key=node.node_key,
                    status="active",
                    mastery_score=node.mastery_score,
                )
        return dag

from uuid import uuid4

from app.core.exceptions import ForbiddenError, NotFoundError
from app.modules.agents.graph import build_curriculum_graph
from app.modules.agents.prompts import build_diagnostic_quiz_prompts
from app.modules.agents.runner import StructuredAgentRunner
from app.modules.agents.state import DiagnosticQuizOutput
from app.modules.auth.schemas import UserPublicDTO
from app.modules.curriculum.schemas import (
    CurriculumDetailDTO,
    DiagnosticRequest,
    DiagnosticResponse,
    GenerateCurriculumRequest,
)
from app.modules.learners.repository import (
    AssignmentRepositoryProtocol,
    CurriculumDAGRepositoryProtocol,
    LearnerRepositoryProtocol,
)
from app.modules.learners.schemas import (
    CriticDiffDTO,
    CurriculumDAGDTO,
    DAGEdgeDTO,
    DAGNodeDTO,
)
from app.modules.syllabus.repository import SyllabusRepositoryProtocol
from app.modules.telemetry.service import TelemetryService


class CurriculumService:
    """Orchestrates live diagnostic quiz generation and Critic-verified Curriculum DAG creation."""

    def __init__(
        self,
        syllabus_repo: SyllabusRepositoryProtocol,
        learner_repo: LearnerRepositoryProtocol,
        dag_repo: CurriculumDAGRepositoryProtocol,
        assignment_repo: AssignmentRepositoryProtocol,
        runner: StructuredAgentRunner,
        telemetry: TelemetryService,
    ) -> None:
        self._syllabus_repo = syllabus_repo
        self._learner_repo = learner_repo
        self._dag_repo = dag_repo
        self._assignment_repo = assignment_repo
        self._runner = runner
        self._telemetry = telemetry

    async def _require_owned_syllabus(self, user: UserPublicDTO, syllabus_id: str):
        syllabus = await self._syllabus_repo.get_syllabus(syllabus_id)
        if syllabus is None:
            raise NotFoundError("Syllabus not found.")
        if syllabus.user_id != user.id and user.role != "teacher":
            raise ForbiddenError("You do not have access to this syllabus.")
        return syllabus

    async def _get_grounded_context(self, syllabus_id: str, query: str) -> str:
        hits = await self._syllabus_repo.search_chunks(syllabus_id, query=query, top_k=6)
        if not hits:
            hits = await self._syllabus_repo.list_chunks(syllabus_id)
        return "\n".join(f"[{h.page_or_section}] {h.text}" for h in hits[:6])

    async def generate_diagnostic(
        self, user: UserPublicDTO, payload: DiagnosticRequest
    ) -> DiagnosticResponse:
        syllabus = await self._require_owned_syllabus(user, payload.syllabus_id)
        session_id = str(uuid4())
        context = await self._get_grounded_context(syllabus.id, syllabus.title)
        sys_p, usr_p = build_diagnostic_quiz_prompts(syllabus.title, context)
        quiz = await self._runner.run_structured(
            session_id=session_id,
            agent_name="ProfilerAgent",
            system_prompt=sys_p,
            user_prompt=usr_p,
            output_schema=DiagnosticQuizOutput,
        )
        return DiagnosticResponse(
            session_id=session_id,
            syllabus_id=syllabus.id,
            questions=quiz.questions,
        )

    async def generate_curriculum(
        self, user: UserPublicDTO, payload: GenerateCurriculumRequest
    ) -> CurriculumDAGDTO:
        syllabus = await self._require_owned_syllabus(user, payload.syllabus_id)
        session_id = payload.session_id or str(uuid4())
        context = await self._get_grounded_context(syllabus.id, syllabus.title)

        graph = build_curriculum_graph(runner=self._runner, telemetry=self._telemetry)
        final_state = await graph.ainvoke(
            {
                "session_id": session_id,
                "syllabus_title": syllabus.title,
                "grounded_context": context,
                "diagnostic_qa": [
                    {"question": a.question, "answer": a.answer}
                    for a in payload.diagnostic_answers
                ],
                "revision": 0,
                "critic_diffs": [],
            }
        )

        profile = final_state["profile"]
        diag_score = float(profile["diagnostic_score"])
        pace = str(profile["learning_pace"])
        if payload.diagnostic_mode == "skip_intelligent":
            diag_score = max(diag_score, 0.90)
            pace = "accelerated"
        elif payload.diagnostic_mode == "skip_weak":
            diag_score = min(diag_score, 0.30)
            pace = "intensive"
        elif payload.diagnostic_mode == "skip_no_profile":
            diag_score = 0.0
            pace = ""

        learner = await self._learner_repo.create_learner(
            user_id=user.id,
            syllabus_id=syllabus.id,
            diagnostic_score=diag_score,
            learning_pace=pace,
        )

        draft = final_state["draft"]
        raw_nodes = draft["nodes"]
        valid_keys = {n["node_key"] for n in raw_nodes}
        edges = [
            DAGEdgeDTO(source_node_key=e["source_node_key"], target_node_key=e["target_node_key"])
            for e in draft.get("edges", [])
            if e["source_node_key"] in valid_keys
            and e["target_node_key"] in valid_keys
            and e["source_node_key"] != e["target_node_key"]
        ]
        targets = {e.target_node_key for e in edges}

        nodes = [
            DAGNodeDTO(
                node_key=n["node_key"],
                title=n["title"],
                description=n["description"],
                bloom_level=n["bloom_level"],
                status="active" if n["node_key"] not in targets else "locked",
                mastery_score=0.0,
                is_remedial=False,
                source_citation=n.get("source_citation", ""),
                order_index=idx,
            )
            for idx, n in enumerate(raw_nodes)
        ]

        diffs = [CriticDiffDTO.model_validate(d) for d in final_state.get("critic_diffs", [])]
        return await self._dag_repo.save_dag(
            user_id=user.id,
            syllabus_id=syllabus.id,
            learner_id=learner.id,
            title=draft.get("title") or syllabus.title,
            nodes=nodes,
            edges=edges,
            critic_diffs=diffs,
            session_id=session_id,
        )

    async def get_curriculum_detail(
        self, user: UserPublicDTO, curriculum_id: str
    ) -> CurriculumDetailDTO:
        dag = await self._dag_repo.get_dag(curriculum_id)
        if dag is None:
            raise NotFoundError("Curriculum not found.")
        if dag.user_id != user.id and user.role != "teacher":
            raise ForbiddenError("You do not have access to this curriculum.")

        learner = await self._learner_repo.get_learner(dag.learner_id)
        if learner is None:
            raise NotFoundError("Learner profile not found.")
        assignments = await self._assignment_repo.list_by_curriculum(curriculum_id)
        misconceptions = await self._learner_repo.list_misconceptions(curriculum_id)
        return CurriculumDetailDTO(
            dag=dag,
            learner=learner,
            assignments=assignments,
            misconceptions=misconceptions,
            session_id=dag.session_id or curriculum_id,
        )

    async def list_curricula(self, user: UserPublicDTO) -> list[CurriculumDAGDTO]:
        return await self._dag_repo.list_dags_by_user(user.id)

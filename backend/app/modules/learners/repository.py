import json
from collections import defaultdict, deque
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import DomainConflictError, DomainValidationError, NotFoundError
from app.models.orm import (
    AssignmentModel,
    AttemptModel,
    CurriculumDAGModel,
    DAGEdgeModel,
    DAGNodeModel,
    LearnerProfileModel,
    LLMCacheModel,
    MisconceptionModel,
    TelemetryMetricModel,
)
from app.modules.learners.schemas import (
    AssignmentDTO,
    AttemptDTO,
    CriticDiffDTO,
    CurriculumDAGDTO,
    DAGEdgeDTO,
    DAGNodeDTO,
    LearnerDTO,
    MisconceptionDTO,
    TelemetryMetricDTO,
)


def validate_acyclic_dag(nodes: list[DAGNodeDTO], edges: list[DAGEdgeDTO]) -> None:
    """Enforce unique node keys, valid endpoints, and topological acyclicity."""
    if not nodes:
        raise DomainValidationError("Curriculum DAG must contain at least one node.")

    keys = [n.node_key for n in nodes]
    key_set = set(keys)
    if len(key_set) != len(keys):
        raise DomainValidationError("Curriculum DAG contains duplicate node keys.")

    adj: dict[str, list[str]] = defaultdict(list)
    indegree: dict[str, int] = {k: 0 for k in key_set}

    for edge in edges:
        if edge.source_node_key not in key_set or edge.target_node_key not in key_set:
            raise DomainValidationError(
                f"Edge ({edge.source_node_key} -> {edge.target_node_key}) references unknown node."
            )
        if edge.source_node_key == edge.target_node_key:
            raise DomainConflictError(
                code="DAG_CYCLE_DETECTED",
                message=f"Self-loop detected on node '{edge.source_node_key}'.",
            )
        adj[edge.source_node_key].append(edge.target_node_key)
        indegree[edge.target_node_key] += 1

    queue = deque([k for k, deg in indegree.items() if deg == 0])
    visited = 0
    while queue:
        curr = queue.popleft()
        visited += 1
        for nxt in adj[curr]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)

    if visited != len(key_set):
        raise DomainConflictError(
            code="DAG_CYCLE_DETECTED",
            message="Curriculum DAG contains a prerequisite cycle.",
        )


def _clamp_score(value: float) -> float:
    return max(0.0, min(1.0, round(value, 4)))


class LearnerRepositoryProtocol(Protocol):
    async def create_learner(
        self, user_id: str, syllabus_id: str, diagnostic_score: float, learning_pace: str
    ) -> LearnerDTO: ...

    async def get_learner(self, learner_id: str) -> LearnerDTO | None: ...

    async def update_learner_profile(
        self, learner_id: str, diagnostic_score: float, learning_pace: str
    ) -> LearnerDTO | None: ...

    async def log_misconception(
        self,
        learner_id: str,
        curriculum_id: str,
        node_key: str,
        summary: str,
        root_cause: str,
    ) -> MisconceptionDTO: ...

    async def list_misconceptions(self, curriculum_id: str) -> list[MisconceptionDTO]: ...


class CurriculumDAGRepositoryProtocol(Protocol):
    async def save_dag(
        self,
        user_id: str,
        syllabus_id: str,
        learner_id: str,
        title: str,
        nodes: list[DAGNodeDTO],
        edges: list[DAGEdgeDTO],
        critic_diffs: list[CriticDiffDTO],
        session_id: str = "",
    ) -> CurriculumDAGDTO: ...

    async def get_dag(self, curriculum_id: str) -> CurriculumDAGDTO | None: ...

    async def list_dags_by_user(self, user_id: str) -> list[CurriculumDAGDTO]: ...

    async def update_node_status(
        self, curriculum_id: str, node_key: str, status: str, mastery_score: float
    ) -> CurriculumDAGDTO: ...

    async def insert_remedial_node(
        self,
        curriculum_id: str,
        after_node_key: str,
        remedial_node: DAGNodeDTO,
    ) -> CurriculumDAGDTO: ...


class AssignmentRepositoryProtocol(Protocol):
    async def save_assignment(
        self,
        curriculum_id: str,
        node_key: str,
        assignment_type: str,
        prompt: str,
        rubric: list[str],
        starter_code: str = "",
        unit_tests: str = "",
    ) -> AssignmentDTO: ...

    async def get_assignment(self, assignment_id: str) -> AssignmentDTO | None: ...

    async def list_by_curriculum(self, curriculum_id: str) -> list[AssignmentDTO]: ...

    async def list_by_node(self, curriculum_id: str, node_key: str) -> list[AssignmentDTO]: ...

    async def record_attempt(
        self,
        assignment_id: str,
        user_id: str,
        submitted_answer: str,
        score: float,
        passed: bool,
        feedback: str,
        sandbox_output: str = "",
    ) -> AttemptDTO: ...

    async def list_attempts_for_curriculum(self, curriculum_id: str) -> list[AttemptDTO]: ...


class TelemetryMetricRepositoryProtocol(Protocol):
    async def get_cached_response(self, prompt_hash: str) -> tuple[str, str, str] | None: ...

    async def put_cached_response(
        self, prompt_hash: str, provider: str, model: str, response_json: str
    ) -> None: ...

    async def record_metric(
        self,
        session_id: str,
        agent_name: str,
        event_type: str,
        provider: str = "",
        cached: bool = False,
        latency_ms: int = 0,
        details_json: str = "{}",
    ) -> TelemetryMetricDTO: ...

    async def get_session_metrics(self, session_id: str) -> list[TelemetryMetricDTO]: ...


class SQLiteLearnerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_learner(
        self, user_id: str, syllabus_id: str, diagnostic_score: float, learning_pace: str
    ) -> LearnerDTO:
        model = LearnerProfileModel(
            user_id=user_id,
            syllabus_id=syllabus_id,
            diagnostic_score=_clamp_score(diagnostic_score),
            learning_pace=learning_pace,
        )
        self._session.add(model)
        await self._session.commit()
        await self._session.refresh(model)
        return LearnerDTO(
            id=model.id,
            user_id=model.user_id,
            syllabus_id=model.syllabus_id,
            diagnostic_score=model.diagnostic_score,
            learning_pace=model.learning_pace,
            misconceptions=[],
            created_at=model.created_at,
        )

    async def get_learner(self, learner_id: str) -> LearnerDTO | None:
        stmt = select(LearnerProfileModel).where(LearnerProfileModel.id == learner_id)
        model = (await self._session.execute(stmt)).scalar_one_or_none()
        if model is None:
            return None

        m_stmt = (
            select(MisconceptionModel)
            .where(MisconceptionModel.learner_id == learner_id)
            .order_by(MisconceptionModel.created_at.desc())
        )
        misconceptions = [
            MisconceptionDTO.model_validate(m)
            for m in (await self._session.execute(m_stmt)).scalars().all()
        ]
        return LearnerDTO(
            id=model.id,
            user_id=model.user_id,
            syllabus_id=model.syllabus_id,
            diagnostic_score=model.diagnostic_score,
            learning_pace=model.learning_pace,
            misconceptions=misconceptions,
            created_at=model.created_at,
        )

    async def update_learner_profile(
        self, learner_id: str, diagnostic_score: float, learning_pace: str
    ) -> LearnerDTO | None:
        stmt = select(LearnerProfileModel).where(LearnerProfileModel.id == learner_id)
        model = (await self._session.execute(stmt)).scalar_one_or_none()
        if model is None:
            return None
        model.diagnostic_score = _clamp_score(diagnostic_score)
        model.learning_pace = learning_pace.strip() or model.learning_pace
        await self._session.commit()
        return await self.get_learner(learner_id)

    async def log_misconception(
        self,
        learner_id: str,
        curriculum_id: str,
        node_key: str,
        summary: str,
        root_cause: str,
    ) -> MisconceptionDTO:
        model = MisconceptionModel(
            learner_id=learner_id,
            curriculum_id=curriculum_id,
            node_key=node_key,
            summary=summary[:255],
            root_cause=root_cause,
        )
        self._session.add(model)
        await self._session.commit()
        await self._session.refresh(model)
        return MisconceptionDTO.model_validate(model)

    async def list_misconceptions(self, curriculum_id: str) -> list[MisconceptionDTO]:
        stmt = (
            select(MisconceptionModel)
            .where(MisconceptionModel.curriculum_id == curriculum_id)
            .order_by(MisconceptionModel.created_at.desc())
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [MisconceptionDTO.model_validate(r) for r in rows]


class SQLiteCurriculumDAGRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_dag(
        self,
        user_id: str,
        syllabus_id: str,
        learner_id: str,
        title: str,
        nodes: list[DAGNodeDTO],
        edges: list[DAGEdgeDTO],
        critic_diffs: list[CriticDiffDTO],
        session_id: str = "",
    ) -> CurriculumDAGDTO:
        validate_acyclic_dag(nodes, edges)
        dag = CurriculumDAGModel(
            user_id=user_id,
            syllabus_id=syllabus_id,
            learner_id=learner_id,
            title=title[:255],
            session_id=session_id,
            critic_diffs_json=json.dumps([d.model_dump() for d in critic_diffs]),
        )
        self._session.add(dag)
        await self._session.flush()

        for node in nodes:
            self._session.add(
                DAGNodeModel(
                    curriculum_id=dag.id,
                    node_key=node.node_key,
                    title=node.title[:255],
                    description=node.description,
                    bloom_level=node.bloom_level,
                    status=node.status,
                    mastery_score=_clamp_score(node.mastery_score),
                    is_remedial=node.is_remedial,
                    source_citation=node.source_citation[:255],
                    order_index=node.order_index,
                )
            )

        for edge in edges:
            self._session.add(
                DAGEdgeModel(
                    curriculum_id=dag.id,
                    source_node_key=edge.source_node_key,
                    target_node_key=edge.target_node_key,
                )
            )

        await self._session.commit()
        return await self.get_dag(dag.id)  # type: ignore[return-value]

    async def get_dag(self, curriculum_id: str) -> CurriculumDAGDTO | None:
        stmt = select(CurriculumDAGModel).where(CurriculumDAGModel.id == curriculum_id)
        dag = (await self._session.execute(stmt)).scalar_one_or_none()
        if dag is None:
            return None

        node_rows = (
            (
                await self._session.execute(
                    select(DAGNodeModel)
                    .where(DAGNodeModel.curriculum_id == curriculum_id)
                    .order_by(DAGNodeModel.order_index.asc())
                )
            )
            .scalars()
            .all()
        )
        edge_rows = (
            (
                await self._session.execute(
                    select(DAGEdgeModel).where(DAGEdgeModel.curriculum_id == curriculum_id)
                )
            )
            .scalars()
            .all()
        )

        nodes = [
            DAGNodeDTO(
                node_key=n.node_key,
                title=n.title,
                description=n.description,
                bloom_level=n.bloom_level,  # type: ignore[arg-type]
                status=n.status,  # type: ignore[arg-type]
                mastery_score=n.mastery_score,
                is_remedial=n.is_remedial,
                source_citation=n.source_citation,
                order_index=n.order_index,
            )
            for n in node_rows
        ]
        edges = [
            DAGEdgeDTO(source_node_key=e.source_node_key, target_node_key=e.target_node_key)
            for e in edge_rows
        ]
        diffs = [CriticDiffDTO.model_validate(d) for d in json.loads(dag.critic_diffs_json or "[]")]
        return CurriculumDAGDTO(
            id=dag.id,
            user_id=dag.user_id,
            syllabus_id=dag.syllabus_id,
            learner_id=dag.learner_id,
            title=dag.title,
            session_id=dag.session_id or dag.id,
            nodes=nodes,
            edges=edges,
            critic_diffs=diffs,
            created_at=dag.created_at,
        )

    async def list_dags_by_user(self, user_id: str) -> list[CurriculumDAGDTO]:
        stmt = (
            select(CurriculumDAGModel)
            .where(CurriculumDAGModel.user_id == user_id)
            .order_by(CurriculumDAGModel.created_at.desc())
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        dags: list[CurriculumDAGDTO] = []
        for row in rows:
            dag = await self.get_dag(row.id)
            if dag is not None:
                dags.append(dag)
        return dags

    async def update_node_status(
        self, curriculum_id: str, node_key: str, status: str, mastery_score: float
    ) -> CurriculumDAGDTO:
        stmt = select(DAGNodeModel).where(
            DAGNodeModel.curriculum_id == curriculum_id,
            DAGNodeModel.node_key == node_key,
        )
        node = (await self._session.execute(stmt)).scalar_one_or_none()
        if node is None:
            raise NotFoundError(f"DAG node '{node_key}' not found.")

        node.status = status
        node.mastery_score = _clamp_score(mastery_score)
        await self._session.commit()
        return await self.get_dag(curriculum_id)  # type: ignore[return-value]

    async def insert_remedial_node(
        self,
        curriculum_id: str,
        after_node_key: str,
        remedial_node: DAGNodeDTO,
    ) -> CurriculumDAGDTO:
        current = await self.get_dag(curriculum_id)
        if current is None:
            raise NotFoundError("Curriculum DAG not found.")

        new_edge = DAGEdgeDTO(
            source_node_key=after_node_key, target_node_key=remedial_node.node_key
        )
        candidate_nodes = [*current.nodes, remedial_node]
        candidate_edges = [*current.edges, new_edge]
        validate_acyclic_dag(candidate_nodes, candidate_edges)

        self._session.add(
            DAGNodeModel(
                curriculum_id=curriculum_id,
                node_key=remedial_node.node_key,
                title=remedial_node.title[:255],
                description=remedial_node.description,
                bloom_level=remedial_node.bloom_level,
                status="remedial",
                mastery_score=_clamp_score(remedial_node.mastery_score),
                is_remedial=True,
                source_citation=remedial_node.source_citation[:255],
                order_index=remedial_node.order_index,
            )
        )
        self._session.add(
            DAGEdgeModel(
                curriculum_id=curriculum_id,
                source_node_key=new_edge.source_node_key,
                target_node_key=new_edge.target_node_key,
            )
        )
        await self._session.commit()
        return await self.get_dag(curriculum_id)  # type: ignore[return-value]


class SQLiteAssignmentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_dto(model: AssignmentModel) -> AssignmentDTO:
        return AssignmentDTO(
            id=model.id,
            curriculum_id=model.curriculum_id,
            node_key=model.node_key,
            assignment_type=model.assignment_type,  # type: ignore[arg-type]
            prompt=model.prompt,
            rubric=json.loads(model.rubric_json or "[]"),
            starter_code=model.starter_code,
            unit_tests=model.unit_tests,
            created_at=model.created_at,
        )

    async def save_assignment(
        self,
        curriculum_id: str,
        node_key: str,
        assignment_type: str,
        prompt: str,
        rubric: list[str],
        starter_code: str = "",
        unit_tests: str = "",
    ) -> AssignmentDTO:
        model = AssignmentModel(
            curriculum_id=curriculum_id,
            node_key=node_key,
            assignment_type=assignment_type,
            prompt=prompt,
            rubric_json=json.dumps(rubric),
            starter_code=starter_code,
            unit_tests=unit_tests,
        )
        self._session.add(model)
        await self._session.commit()
        await self._session.refresh(model)
        return self._to_dto(model)

    async def get_assignment(self, assignment_id: str) -> AssignmentDTO | None:
        stmt = select(AssignmentModel).where(AssignmentModel.id == assignment_id)
        model = (await self._session.execute(stmt)).scalar_one_or_none()
        return self._to_dto(model) if model else None

    async def list_by_curriculum(self, curriculum_id: str) -> list[AssignmentDTO]:
        stmt = (
            select(AssignmentModel)
            .where(AssignmentModel.curriculum_id == curriculum_id)
            .order_by(AssignmentModel.created_at.asc())
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [self._to_dto(r) for r in rows]

    async def list_by_node(self, curriculum_id: str, node_key: str) -> list[AssignmentDTO]:
        stmt = (
            select(AssignmentModel)
            .where(
                AssignmentModel.curriculum_id == curriculum_id,
                AssignmentModel.node_key == node_key,
            )
            .order_by(AssignmentModel.created_at.desc())
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [self._to_dto(r) for r in rows]

    async def record_attempt(
        self,
        assignment_id: str,
        user_id: str,
        submitted_answer: str,
        score: float,
        passed: bool,
        feedback: str,
        sandbox_output: str = "",
    ) -> AttemptDTO:
        model = AttemptModel(
            assignment_id=assignment_id,
            user_id=user_id,
            submitted_answer=submitted_answer,
            score=_clamp_score(score),
            passed=passed,
            feedback=feedback,
            sandbox_output=sandbox_output,
        )
        self._session.add(model)
        await self._session.commit()
        await self._session.refresh(model)
        return AttemptDTO(
            id=model.id,
            assignment_id=model.assignment_id,
            user_id=model.user_id,
            submitted_answer=model.submitted_answer,
            score=model.score,
            passed=model.passed,
            feedback=model.feedback,
            sandbox_output=model.sandbox_output,
            created_at=model.created_at,
        )

    async def list_attempts_for_curriculum(self, curriculum_id: str) -> list[AttemptDTO]:
        stmt = (
            select(AttemptModel)
            .join(AssignmentModel, AttemptModel.assignment_id == AssignmentModel.id)
            .where(AssignmentModel.curriculum_id == curriculum_id)
            .order_by(AttemptModel.created_at.desc())
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [
            AttemptDTO(
                id=m.id,
                assignment_id=m.assignment_id,
                user_id=m.user_id,
                submitted_answer=m.submitted_answer,
                score=m.score,
                passed=m.passed,
                feedback=m.feedback,
                sandbox_output=m.sandbox_output,
                created_at=m.created_at,
            )
            for m in rows
        ]


class SQLiteTelemetryMetricRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_cached_response(self, prompt_hash: str) -> tuple[str, str, str] | None:
        stmt = select(LLMCacheModel).where(LLMCacheModel.prompt_hash == prompt_hash)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None:
            return None
        return (row.provider, row.model, row.response_json)

    async def put_cached_response(
        self, prompt_hash: str, provider: str, model: str, response_json: str
    ) -> None:
        await self._session.execute(
            delete(LLMCacheModel).where(LLMCacheModel.prompt_hash == prompt_hash)
        )
        self._session.add(
            LLMCacheModel(
                prompt_hash=prompt_hash,
                provider=provider,
                model=model,
                response_json=response_json,
            )
        )
        await self._session.commit()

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
        model = TelemetryMetricModel(
            session_id=session_id,
            agent_name=agent_name,
            event_type=event_type,
            provider=provider,
            cached=cached,
            latency_ms=latency_ms,
            details_json=details_json,
        )
        self._session.add(model)
        await self._session.commit()
        await self._session.refresh(model)
        return TelemetryMetricDTO(
            id=model.id,
            session_id=model.session_id,
            agent_name=model.agent_name,
            event_type=model.event_type,
            provider=model.provider,
            cached=model.cached,
            latency_ms=model.latency_ms,
            details_json=model.details_json,
            created_at=model.created_at,
        )

    async def get_session_metrics(self, session_id: str) -> list[TelemetryMetricDTO]:
        stmt = (
            select(TelemetryMetricModel)
            .where(TelemetryMetricModel.session_id == session_id)
            .order_by(TelemetryMetricModel.created_at.asc())
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [
            TelemetryMetricDTO(
                id=r.id,
                session_id=r.session_id,
                agent_name=r.agent_name,
                event_type=r.event_type,
                provider=r.provider,
                cached=r.cached,
                latency_ms=r.latency_ms,
                details_json=r.details_json,
                created_at=r.created_at,
            )
            for r in rows
        ]

import json
from pathlib import Path
from typing import Any

import pytest

from app.core.exceptions import ForbiddenError, NotFoundError
from app.modules.agents.runner import StructuredAgentRunner
from app.modules.explainer.service import ExplainerService
from app.modules.learners.schemas import (
    AssignmentDTO,
    CurriculumDAGDTO,
    DAGEdgeDTO,
    DAGNodeDTO,
    MisconceptionDTO,
    TelemetryMetricDTO,
)
from app.modules.telemetry.service import TelemetryService
from app.providers.llm.base import LLMResponse
from app.providers.llm.router import FailoverCachedLLMRouter
from app.providers.vector_store import ChunkHit


class _SlideMockLLM:
    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> LLMResponse:
        return LLMResponse(
            content=json.dumps(
                {
                    "summary": "Step-by-step walkthrough of FIFO traversal.",
                    "slides": [
                        {
                            "title": "Why Queue Matters",
                            "explanation": "BFS explores neighbors level by level using FIFO.",
                            "mermaid_diagram": "flowchart LR\n  A[Start] --> B[Queue]",
                            "key_takeaway": "Use deque.popleft() for O(1) pops.",
                            "source_citation": "Unit 1",
                        },
                        {
                            "title": "Trace Example",
                            "explanation": "Push start, pop front, enqueue unvisited neighbors.",
                            "mermaid_diagram": "",
                            "key_takeaway": "Mark visited on enqueue to avoid duplicates.",
                            "source_citation": "Unit 1",
                        },
                        {
                            "title": "Complexity Check",
                            "explanation": "Runs in O(V + E) time across adjacency lists.",
                            "mermaid_diagram": "",
                            "key_takeaway": "Linear in vertices plus edges.",
                            "source_citation": "Unit 1",
                        },
                    ],
                }
            ),
            provider="groq",
            model="llama-3.3-70b-versatile",
            cached=False,
            latency_ms=8,
        )


class _NoopMetricRepo:
    async def get_cached_response(self, prompt_hash: str) -> None:
        return None

    async def put_cached_response(
        self, prompt_hash: str, provider: str, model: str, response_json: str
    ) -> None:
        return None

    async def record_metric(self, *args: Any, **kwargs: Any) -> TelemetryMetricDTO:
        from datetime import UTC, datetime

        return TelemetryMetricDTO(
            id="m1",
            session_id="s1",
            agent_name="ExplainerAgent",
            event_type="completed",
            provider="groq",
            cached=False,
            latency_ms=8,
            details_json="{}",
            created_at=datetime.now(UTC),
        )

    async def get_session_metrics(self, session_id: str) -> list[TelemetryMetricDTO]:
        return []


def _sample_dag() -> CurriculumDAGDTO:
    from datetime import UTC, datetime

    return CurriculumDAGDTO(
        id="cur-1",
        user_id="user-1",
        syllabus_id="syl-1",
        learner_id="learn-1",
        title="Graph Algorithms",
        nodes=[
            DAGNodeDTO(
                node_key="n1",
                title="BFS Traversal Basics",
                description="Level-order graph search",
                bloom_level="Understand",
                status="active",
                mastery_score=0.4,
                is_remedial=False,
                source_citation="Unit 1",
                order_index=0,
            ),
            DAGNodeDTO(
                node_key="n1_remedial",
                title="FIFO Queue Drill",
                description="Remedial drill on queue operations",
                bloom_level="Understand",
                status="remedial",
                mastery_score=0.0,
                is_remedial=True,
                source_citation="Adaptive Remediation",
                order_index=1,
            ),
        ],
        edges=[DAGEdgeDTO(source_node_key="n1", target_node_key="n1_remedial")],
        critic_diffs=[],
        created_at=datetime.now(UTC),
    )


def test_resolve_safe_video_path_blocks_traversal(tmp_path: Path) -> None:
    videos = tmp_path / "videos"
    videos.mkdir()
    (videos / "bfs_overview.mp4").write_bytes(b"fake-mp4-bytes")

    service = ExplainerService(
        dag_repo=None,  # type: ignore[arg-type]
        syllabus_repo=None,  # type: ignore[arg-type]
        assignment_repo=None,  # type: ignore[arg-type]
        learner_repo=None,  # type: ignore[arg-type]
        agent_runner=None,  # type: ignore[arg-type]
        videos_dir=videos,
    )

    resolved = service.resolve_safe_video_path("bfs_overview.mp4")
    assert resolved.name == "bfs_overview.mp4"

    with pytest.raises(ForbiddenError):
        service.resolve_safe_video_path("../secret.mp4")
    with pytest.raises(ForbiddenError):
        service.resolve_safe_video_path("not_a_video.txt")
    with pytest.raises(NotFoundError):
        service.resolve_safe_video_path("missing.mp4")


async def test_hybrid_explainer_matches_manifest_and_generates_live_slides_for_remedial(
    tmp_path: Path,
) -> None:
    from datetime import UTC, datetime

    videos = tmp_path / "videos"
    videos.mkdir()
    (videos / "bfs_overview.mp4").write_bytes(b"mp4data")
    (videos / "manifest.json").write_text(
        json.dumps(
            {"mappings": [{"keywords": ["bfs", "breadth-first"], "file": "bfs_overview.mp4"}]}
        ),
        encoding="utf-8",
    )

    dag = _sample_dag()

    class _DAGRepo:
        async def get_dag(self, curriculum_id: str) -> CurriculumDAGDTO | None:
            return dag if curriculum_id == "cur-1" else None

    class _SylRepo:
        async def search_chunks(
            self, syllabus_id: str, query: str, top_k: int = 4
        ) -> list[ChunkHit]:
            return [
                ChunkHit(
                    chunk_id="c1",
                    syllabus_id=syllabus_id,
                    page_or_section="Unit 1",
                    text="BFS uses a FIFO queue.",
                    score=1.0,
                )
            ]

        async def list_chunks(self, syllabus_id: str) -> list[ChunkHit]:
            return await self.search_chunks(syllabus_id, "")

    class _AsgRepo:
        async def list_by_curriculum(self, curriculum_id: str) -> list[AssignmentDTO]:
            return [
                AssignmentDTO(
                    id="a1",
                    curriculum_id=curriculum_id,
                    node_key="n1",
                    assignment_type="conceptual",
                    prompt="Explain BFS queue usage.",
                    rubric=["Mentions FIFO"],
                    created_at=datetime.now(UTC),
                )
            ]

    class _LearnRepo:
        async def list_misconceptions(self, curriculum_id: str) -> list[MisconceptionDTO]:
            return [
                MisconceptionDTO(
                    id="mis-1",
                    learner_id="learn-1",
                    curriculum_id=curriculum_id,
                    node_key="n1",
                    summary="Confuses stack with queue",
                    root_cause="Used LIFO instead of FIFO",
                    resolved=False,
                    created_at=datetime.now(UTC),
                )
            ]

    runner = StructuredAgentRunner(
        llm=FailoverCachedLLMRouter(providers=[("groq", _SlideMockLLM())]),
        telemetry=TelemetryService(metric_repo=_NoopMetricRepo()),
    )
    service = ExplainerService(
        dag_repo=_DAGRepo(),  # type: ignore[arg-type]
        syllabus_repo=_SylRepo(),  # type: ignore[arg-type]
        assignment_repo=_AsgRepo(),  # type: ignore[arg-type]
        learner_repo=_LearnRepo(),  # type: ignore[arg-type]
        agent_runner=runner,
        videos_dir=videos,
    )

    from app.modules.auth.schemas import UserPublicDTO

    user = UserPublicDTO(
        id="user-1",
        email="s@kiet.edu",
        full_name="Student",
        role="student",
        created_at=datetime.now(UTC),
    )

    # 1. Preset non-remedial node matches manifest MP4
    vid_res = await service.get_node_explainer(user=user, curriculum_id="cur-1", node_key="n1")
    assert vid_res.mode == "notebooklm_video"
    assert vid_res.video_url == "/api/explainer/videos/bfs_overview.mp4"

    # 2. Remedial node always gets live tailored Mermaid slides
    slide_res = await service.get_node_explainer(
        user=user, curriculum_id="cur-1", node_key="n1_remedial"
    )
    assert slide_res.mode == "live_slides"
    assert len(slide_res.slides) == 3
    assert "flowchart" in slide_res.slides[0].mermaid_diagram

    # 3. Export packs produce rich Markdown
    teacher_md = await service.build_export_markdown(
        user=user, curriculum_id="cur-1", fmt="teacher"
    )
    assert "Bloom" in teacher_md
    assert "Explain BFS queue usage." in teacher_md

    nlm_md = await service.build_export_markdown(
        user=user, curriculum_id="cur-1", fmt="notebooklm"
    )
    assert "NotebookLM Studio Prompt" in nlm_md
    assert "Confuses stack with queue" in nlm_md

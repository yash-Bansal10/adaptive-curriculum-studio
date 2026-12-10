import json
from typing import Any

from app.modules.agents.graph import (
    build_assignment_graph,
    build_curriculum_graph,
    build_evaluation_graph,
)
from app.modules.agents.runner import StructuredAgentRunner
from app.modules.learners.schemas import TelemetryMetricDTO
from app.modules.telemetry.service import TelemetryService
from app.providers.llm.base import LLMResponse
from app.providers.llm.router import FailoverCachedLLMRouter


class _SequenceMockLLM:
    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self._responses = [json.dumps(r) for r in responses]
        self.calls = 0

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> LLMResponse:
        content = self._responses[self.calls]
        self.calls += 1
        return LLMResponse(
            content=content,
            provider="mock",
            model="mock-v1",
            cached=False,
            latency_ms=5,
        )


class _MemRepo:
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
        from datetime import UTC, datetime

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


async def test_curriculum_graph_loops_on_critic_rejection_and_records_diff() -> None:
    mock_llm = _SequenceMockLLM(
        [
            # 1. ProfilerAgent
            {
                "diagnostic_score": 0.4,
                "learning_pace": "moderate",
                "strengths": ["Basic arrays"],
                "gaps": ["Graph traversal"],
            },
            # 2. CurriculumArchitectAgent draft 1 (too broad / wrong Bloom)
            {
                "title": "Algorithms Path",
                "nodes": [
                    {
                        "node_key": "n1",
                        "title": "Graphs Overview",
                        "description": "Learn all graphs",
                        "bloom_level": "Create",
                        "source_citation": "Unit 1",
                    }
                ],
                "edges": [],
            },
            # 3. PedagogicalCriticAgent rejects draft 1
            {
                "approved": False,
                "reason": (
                    "Introductory node must not target Bloom 'Create'; "
                    "split into scaffolded steps."
                ),
                "suggested_fix": "Start with Understand for BFS/DFS then Apply for Shortest Path.",
            },
            # 4. CurriculumArchitectAgent draft 2 (revised)
            {
                "title": "Graph Algorithms Mastery",
                "nodes": [
                    {
                        "node_key": "n1",
                        "title": "BFS & DFS Fundamentals",
                        "description": "Understand queue vs stack traversal.",
                        "bloom_level": "Understand",
                        "source_citation": "Unit 1",
                    },
                    {
                        "node_key": "n2",
                        "title": "Shortest Path Application",
                        "description": "Apply BFS to unweighted shortest paths.",
                        "bloom_level": "Apply",
                        "source_citation": "Unit 1",
                    },
                ],
                "edges": [{"source_node_key": "n1", "target_node_key": "n2"}],
            },
            # 5. PedagogicalCriticAgent approves draft 2
            {
                "approved": True,
                "reason": "Bloom progression and prerequisite edges are sound.",
                "suggested_fix": "",
            },
        ]
    )

    telemetry = TelemetryService(metric_repo=_MemRepo())
    runner = StructuredAgentRunner(
        llm=FailoverCachedLLMRouter(providers=[("mock", mock_llm)]),
        telemetry=telemetry,
    )
    graph = build_curriculum_graph(runner=runner, telemetry=telemetry)

    final_state = await graph.ainvoke(
        {
            "session_id": "sess-cur-1",
            "syllabus_title": "Data Structures",
            "grounded_context": "[Unit 1] BFS uses FIFO queue, DFS uses stack.",
            "diagnostic_qa": [{"question": "Q1", "answer": "Not sure"}],
            "revision": 0,
            "critic_diffs": [],
        }
    )

    assert len(final_state["draft"]["nodes"]) == 2
    assert len(final_state["critic_diffs"]) == 1
    assert "Bloom" in final_state["critic_diffs"][0]["reason"]
    assert final_state["approved"] is True


async def test_assignment_and_evaluation_graphs_trigger_remedial_and_unlock() -> None:
    mock_llm = _SequenceMockLLM(
        [
            # AssignmentGeneratorAgent
            {
                "assignment_type": "conceptual",
                "prompt": "Explain why BFS uses a queue instead of a stack.",
                "rubric": ["Mentions FIFO order", "Links to level-order traversal"],
                "starter_code": "",
                "unit_tests": "",
            },
            # Assignment Critic approves
            {"approved": True, "reason": "Clear conceptual prompt.", "suggested_fix": ""},
            # EvaluatorAgent scores < 0.50 -> triggers remedial branch
            {
                "score": 0.25,
                "passed": False,
                "feedback": "You confused LIFO stack behavior with FIFO level-order traversal.",
                "misconception_summary": "Confuses LIFO stack with FIFO queue in BFS",
                "misconception_root_cause": (
                    "Assumed depth-first backtracking finds shortest hop count."
                ),
                "remedial_node_title": "Queue vs Stack Traversal Drill",
                "remedial_node_description": "Visual trace of FIFO queue expansion in BFS.",
                "remedial_prompt": "Trace the queue contents step-by-step on a 4-node graph.",
                "remedial_rubric": ["Shows FIFO pop from front", "Shows neighbor enqueue"],
            },
        ]
    )

    telemetry = TelemetryService(metric_repo=_MemRepo())
    runner = StructuredAgentRunner(
        llm=FailoverCachedLLMRouter(providers=[("mock", mock_llm)]),
        telemetry=telemetry,
    )

    asg_graph = build_assignment_graph(runner=runner, telemetry=telemetry)
    asg_state = await asg_graph.ainvoke(
        {
            "session_id": "sess-asg-1",
            "node_title": "BFS Fundamentals",
            "node_description": "Understand BFS",
            "bloom_level": "Understand",
            "requested_type": "conceptual",
            "grounded_context": "[Unit 1] BFS uses FIFO queue.",
            "revision": 0,
            "critic_diffs": [],
        }
    )
    assert asg_state["assignment"]["assignment_type"] == "conceptual"

    eval_graph = build_evaluation_graph(runner=runner, telemetry=telemetry)
    eval_state = await eval_graph.ainvoke(
        {
            "session_id": "sess-asg-1",
            "node_key": "n1",
            "node_title": "BFS Fundamentals",
            "assignment_type": "conceptual",
            "prompt": asg_state["assignment"]["prompt"],
            "rubric": asg_state["assignment"]["rubric"],
            "submitted_answer": "BFS uses a stack to go as deep as possible.",
            "sandbox_output": "",
            "sandbox_passed": None,
            "grounded_context": "[Unit 1] BFS uses FIFO queue.",
        }
    )
    assert eval_state["action"] == "inject_remedial"
    assert eval_state["remedial_node"]["is_remedial"] is True
    assert "FIFO" in eval_state["evaluation"]["misconception_summary"]

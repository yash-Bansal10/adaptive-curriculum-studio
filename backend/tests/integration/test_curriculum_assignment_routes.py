import json
from typing import Any

from httpx import AsyncClient

from app.providers.llm.base import LLMResponse
from app.providers.llm.router import FailoverCachedLLMRouter


class _ScriptedLLMProvider:
    def __init__(self, payloads: list[dict[str, Any]]) -> None:
        self._payloads = [json.dumps(p) for p in payloads]
        self._idx = 0

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> LLMResponse:
        item = self._payloads[min(self._idx, len(self._payloads) - 1)]
        self._idx += 1
        return LLMResponse(
            content=item,
            provider="gemini",
            model="gemini-2.5-flash",
            cached=False,
            latency_ms=10,
        )


async def test_full_adaptive_loop_with_remedial_mutation(
    client: AsyncClient, test_settings: Any
) -> None:
    # Override app's LLM router factory via app.state.llm_override for deterministic route test
    scripted = _ScriptedLLMProvider(
        [
            # 1. Diagnostic Quiz
            {
                "questions": [
                    {
                        "id": "q1",
                        "question": "Which data structure drives BFS?",
                        "hint": "FIFO",
                    },
                    {
                        "id": "q2",
                        "question": "What is BFS time complexity?",
                        "hint": "V + E",
                    },
                    {
                        "id": "q3",
                        "question": "When is BFS guaranteed shortest path?",
                        "hint": "Unweighted",
                    },
                ]
            },
            # 2. Profiler assessment
            {
                "diagnostic_score": 0.35,
                "learning_pace": "moderate",
                "strengths": ["Arrays"],
                "gaps": ["BFS queue"],
            },
            # 3. Architect draft 1
            {
                "title": "Graph Algorithms",
                "nodes": [
                    {
                        "node_key": "n1",
                        "title": "BFS Traversal",
                        "description": "Level-order graph search.",
                        "bloom_level": "Understand",
                        "source_citation": "Topic Overview",
                    },
                    {
                        "node_key": "n2",
                        "title": "Shortest Paths",
                        "description": "Apply BFS to find shortest paths.",
                        "bloom_level": "Apply",
                        "source_citation": "Topic Overview",
                    },
                ],
                "edges": [{"source_node_key": "n1", "target_node_key": "n2"}],
            },
            # 4. Critic approves
            {"approved": True, "reason": "Good progression.", "suggested_fix": ""},
            # 5. Assignment Generator (python_coding)
            {
                "assignment_type": "python_coding",
                "prompt": "Implement bfs_order(graph, start) returning list of visited nodes.",
                "rubric": ["Visits nodes in BFS level order"],
                "starter_code": "def bfs_order(graph, start):\n    return []\n",
                "unit_tests": (
                    "assert bfs_order({'A': ['B', 'C'], 'B': [], 'C': []}, 'A') "
                    "== ['A', 'B', 'C']"
                ),
            },
            # 6. Assignment Critic approves
            {"approved": True, "reason": "Clear test case.", "suggested_fix": ""},
            # 7. Evaluator diagnoses failure -> remedial node injected
            {
                "score": 0.2,
                "passed": False,
                "feedback": "Returned empty list; review queue initialization.",
                "misconception_summary": "Missing FIFO queue loop in BFS",
                "misconception_root_cause": "Did not enqueue start node or iterate neighbors.",
                "remedial_node_title": "Queue Trace Basics",
                "remedial_node_description": "Step-by-step FIFO queue drill.",
                "remedial_prompt": "Explain how deque.popleft() preserves BFS order.",
                "remedial_rubric": ["Mentions popleft() FIFO behavior"],
            },
        ]
    )

    # Inject deterministic router into FastAPI app state
    from app.main import create_app

    app = create_app(settings=test_settings)
    async with app.router.lifespan_context(app):
        app.state.llm_router_override = FailoverCachedLLMRouter(providers=[("gemini", scripted)])
        from httpx import ASGITransport

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as ac:
            reg = await ac.post(
                "/api/auth/register",
                json={
                    "email": "viva@kiet.edu",
                    "full_name": "Viva Student",
                    "password": "StrongPassword123",
                    "role": "student",
                },
            )
            headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

            syl = await ac.post(
                "/api/syllabus/ingest",
                headers=headers,
                json={
                    "title": "Graph Theory",
                    "topic_text": "BFS uses a FIFO queue for level-order unweighted shortest path.",
                },
            )
            syl_id = syl.json()["id"]

            diag = await ac.post(
                "/api/curriculum/diagnostic",
                headers=headers,
                json={"syllabus_id": syl_id},
            )
            assert diag.status_code == 200
            diag_data = diag.json()
            assert len(diag_data["questions"]) == 3
            session_id = diag_data["session_id"]

            gen_dag = await ac.post(
                "/api/curriculum/generate",
                headers=headers,
                json={
                    "syllabus_id": syl_id,
                    "session_id": session_id,
                    "diagnostic_answers": [
                        {"question_id": "q1", "question": "Q1", "answer": "Stack?"}
                    ],
                },
            )
            assert gen_dag.status_code == 201
            dag = gen_dag.json()
            assert len(dag["nodes"]) == 2
            assert dag["nodes"][0]["status"] == "active"
            assert dag["nodes"][1]["status"] == "locked"

            asg = await ac.post(
                "/api/assignments/generate",
                headers=headers,
                json={
                    "curriculum_id": dag["id"],
                    "node_key": "n1",
                    "assignment_type": "python_coding",
                    "session_id": session_id,
                },
            )
            assert asg.status_code == 201
            asg_id = asg.json()["id"]

            # Sandbox fails broken code -> Evaluator & Re-Planner injects remedial node
            sub = await ac.post(
                f"/api/assignments/{asg_id}/submit",
                headers=headers,
                json={
                    "submitted_answer": "def bfs_order(graph, start):\n    return []\n",
                    "session_id": session_id,
                },
            )
            assert sub.status_code == 200
            eval_body = sub.json()
            assert eval_body["attempt"]["passed"] is False
            assert eval_body["injected_remedial_node"] is not None
            assert eval_body["injected_remedial_node"]["is_remedial"] is True
            assert len(eval_body["updated_dag"]["nodes"]) == 3
            assert eval_body["remedial_assignment"] is not None

            metrics = await ac.get(f"/api/telemetry/metrics/{session_id}", headers=headers)
            assert metrics.status_code == 200
            assert metrics.json()["total_calls"] >= 6

import json
from typing import Any

from httpx import AsyncClient

from app.main import create_app
from app.providers.llm.base import LLMResponse
from app.providers.llm.router import FailoverCachedLLMRouter


class _ExplainerRouteMockLLM:
    def __init__(self) -> None:
        self._payloads = [
            json.dumps(
                {
                    "diagnostic_score": 0.5,
                    "learning_pace": "moderate",
                    "strengths": ["Basics"],
                    "gaps": ["Trees"],
                }
            ),
            json.dumps(
                {
                    "title": "Binary Trees",
                    "nodes": [
                        {
                            "node_key": "t1",
                            "title": "Tree Traversals",
                            "description": "Inorder, Preorder, Postorder",
                            "bloom_level": "Understand",
                            "source_citation": "Topic Overview",
                        }
                    ],
                    "edges": [],
                }
            ),
            json.dumps({"approved": True, "reason": "Clean.", "suggested_fix": ""}),
            json.dumps(
                {
                    "summary": "Interactive walkthrough of tree traversals.",
                    "slides": [
                        {
                            "title": "Inorder Traversal",
                            "explanation": "Visit left subtree, root, then right subtree.",
                            "mermaid_diagram": "flowchart TD\n  Root --> Left\n  Root --> Right",
                            "key_takeaway": "Produces sorted output on BSTs.",
                            "source_citation": "Topic Overview",
                        },
                        {
                            "title": "Preorder Traversal",
                            "explanation": "Visit root before children.",
                            "mermaid_diagram": "",
                            "key_takeaway": "Useful for serializing trees.",
                            "source_citation": "Topic Overview",
                        },
                        {
                            "title": "Postorder Traversal",
                            "explanation": "Visit children before root.",
                            "mermaid_diagram": "",
                            "key_takeaway": "Ideal for safe deletion.",
                            "source_citation": "Topic Overview",
                        },
                    ],
                }
            ),
        ]
        self._idx = 0

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> LLMResponse:
        content = self._payloads[min(self._idx, len(self._payloads) - 1)]
        self._idx += 1
        return LLMResponse(content=content, provider="gemini", model="gemini-2.5-flash")


async def test_explainer_slides_video_streaming_and_exports(test_settings: Any) -> None:
    videos_dir = test_settings.videos_path
    (videos_dir / "trees_demo.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42")

    app = create_app(settings=test_settings)
    async with app.router.lifespan_context(app):
        app.state.llm_router_override = FailoverCachedLLMRouter(
            providers=[("gemini", _ExplainerRouteMockLLM())]
        )
        from httpx import ASGITransport

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as ac:
            reg = await ac.post(
                "/api/auth/register",
                json={
                    "email": "exp@kiet.edu",
                    "full_name": "Teacher",
                    "password": "StrongPassword123",
                    "role": "teacher",
                },
            )
            headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

            syl = await ac.post(
                "/api/syllabus/ingest",
                headers=headers,
                json={"title": "Trees", "topic_text": "Binary tree traversals inorder preorder."},
            )
            dag = await ac.post(
                "/api/curriculum/generate",
                headers=headers,
                json={
                    "syllabus_id": syl.json()["id"],
                    "diagnostic_answers": [
                        {"question_id": "q1", "question": "What is BST?", "answer": "Sorted tree"}
                    ],
                },
            )
            cid = dag.json()["id"]

            # Live slides fallback
            exp = await ac.get(f"/api/explainer/{cid}/nodes/t1", headers=headers)
            assert exp.status_code == 200
            assert exp.json()["mode"] == "live_slides"
            assert len(exp.json()["slides"]) == 3

            # Video streaming + path traversal block
            vid = await ac.get("/api/explainer/videos/trees_demo.mp4", headers=headers)
            assert vid.status_code == 200
            assert "video/mp4" in vid.headers["content-type"]

            bad = await ac.get("/api/explainer/videos/..%2F..%2Fsecrets.mp4", headers=headers)
            assert bad.status_code == 403

            # Markdown export
            md = await ac.get(
                f"/api/explainer/export/{cid}",
                params={"format": "teacher"},
                headers=headers,
            )
            assert md.status_code == 200
            assert "text/markdown" in md.headers["content-type"]
            assert "Tree Traversals" in md.text

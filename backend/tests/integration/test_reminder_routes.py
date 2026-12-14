import json
from typing import Any

from httpx import AsyncClient

from app.providers.llm.base import LLMResponse
from app.providers.llm.router import FailoverCachedLLMRouter


class _ScriptedRouterLLM:
    def __init__(self, outputs: list[str], fail_all: bool = False) -> None:
        self._outputs = outputs
        self._fail_all = fail_all
        self._idx = 0

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> LLMResponse:
        if self._fail_all:
            raise RuntimeError("Upstream error containing secret token AIzaFAKE-DO-NOT-LEAK")
        content = self._outputs[min(self._idx, len(self._outputs) - 1)]
        self._idx += 1
        return LLMResponse(
            content=content,
            provider="mock",
            model="mock-v1",
            cached=False,
            latency_ms=5,
        )


async def _register_user(client: AsyncClient, email: str) -> dict[str, str]:
    res = await client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "Student",
            "password": "StrongPassword123",
            "role": "student",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def _seed_curriculum(
    client: AsyncClient,
    headers: dict[str, str],
    app_ref: Any,
    diagnostic_mode: str = "skip_intelligent",
) -> str:
    ingest = await client.post(
        "/api/syllabus/ingest",
        headers=headers,
        json={
            "title": "Operating Systems",
            "topic_text": (
                "Process scheduling includes FCFS and Round Robin time slicing. "
                "Virtual memory manages page tables and TLB caching."
            ),
        },
    )
    assert ingest.status_code == 201
    syl_id = ingest.json()["id"]

    app_ref.state.llm_router_override = FailoverCachedLLMRouter(
        providers=[
            (
                "mock",
                _ScriptedRouterLLM(
                    [
                        json.dumps(
                            {
                                "diagnostic_score": 0.45,
                                "learning_pace": "moderate",
                                "strengths": ["Processes"],
                                "gaps": ["Paging"],
                            }
                        ),
                        json.dumps(
                            {
                                "title": "OS Skill Tree",
                                "nodes": [
                                    {
                                        "node_key": "n1",
                                        "title": "Round Robin Scheduling",
                                        "description": "Time-quantum scheduling.",
                                        "bloom_level": "Understand",
                                        "source_citation": "Topic Overview",
                                    }
                                ],
                                "edges": [],
                            }
                        ),
                        json.dumps({"approved": True, "reason": "Clean.", "suggested_fix": ""}),
                    ]
                ),
            )
        ]
    )
    dag_res = await client.post(
        "/api/curriculum/generate",
        headers=headers,
        json={
            "syllabus_id": syl_id,
            "diagnostic_answers": [{"question_id": "q1", "question": "Q1", "answer": "Time"}],
            "diagnostic_mode": diagnostic_mode,
        },
    )
    assert dag_res.status_code == 201
    return str(dag_res.json()["id"])


async def test_reminder_route_normal_boundary_auth_and_safe_failure(
    client: AsyncClient,
) -> None:
    app_ref = client._transport.app  # type: ignore[attr-defined]
    owner_headers = await _register_user(client, "rem_owner@kiet.edu")
    other_headers = await _register_user(client, "rem_other@kiet.edu")
    cur_id = await _seed_curriculum(client, owner_headers, app_ref)

    # 1. Auth & ownership checks
    unauth = await client.post(f"/api/reminders/{cur_id}/weekly", json={})
    assert unauth.status_code == 401

    forbidden = await client.post(
        f"/api/reminders/{cur_id}/weekly", headers=other_headers, json={}
    )
    assert forbidden.status_code == 403

    missing = await client.post(
        "/api/reminders/nonexistent-id/weekly", headers=owner_headers, json={}
    )
    assert missing.status_code == 404

    # 1b. Immediate schedule right after skip_intelligent diagnostic (0 assignments) -> normal
    immediate_json = json.dumps(
        {
            "weekly_goal": "Lighter accelerated schedule from diagnostic.",
            "pace_note": "Student skipped as intelligent; lighter 40-min session.",
            "schedule": [
                {
                    "day": "Monday",
                    "focus_node_key": "n1",
                    "focus_title": "Round Robin Scheduling",
                    "priority": "active",
                    "duration_minutes": 40,
                    "task_summary": "Review Round Robin quantum trade-offs.",
                    "source_citation": "Topic Overview",
                }
            ],
            "reminder_tip": "Proceed directly to practice when ready.",
        }
    )
    app_ref.state.llm_router_override = FailoverCachedLLMRouter(
        providers=[("mock", _ScriptedRouterLLM([immediate_json]))]
    )
    immediate = await client.post(
        f"/api/reminders/{cur_id}/weekly", headers=owner_headers, json={}
    )
    assert immediate.status_code == 200
    assert immediate.json()["student_situation"] == "normal"
    assert immediate.json()["completed_assignments"] == 0
    assert immediate.json()["total_minutes"] == 40

    # 1c. Complete first assignment so LearnerProfilerAgent calibrates profile
    asg_json = json.dumps(
        {
            "assignment_type": "conceptual",
            "prompt": "Explain Round Robin time quantum.",
            "rubric": ["Mentions fixed time slice"],
            "starter_code": "",
            "unit_tests": "",
        }
    )
    eval_json = json.dumps(
        {
            "score": 0.9,
            "passed": True,
            "feedback": "Accurate explanation.",
            "misconception_summary": "",
            "misconception_root_cause": "",
            "remedial_node_title": "",
            "remedial_node_description": "",
            "remedial_prompt": "",
            "remedial_rubric": [],
        }
    )
    app_ref.state.llm_router_override = FailoverCachedLLMRouter(
        providers=[
            (
                "mock",
                _ScriptedRouterLLM(
                    [
                        asg_json,
                        json.dumps({"approved": True, "reason": "Good.", "suggested_fix": ""}),
                        eval_json,
                    ]
                ),
            )
        ]
    )
    gen_asg = await client.post(
        "/api/assignments/generate",
        headers=owner_headers,
        json={"curriculum_id": cur_id, "node_key": "n1", "session_id": "rem-sess-1"},
    )
    assert gen_asg.status_code == 201
    sub_asg = await client.post(
        f"/api/assignments/{gen_asg.json()['id']}/submit",
        headers=owner_headers,
        json={
            "submitted_answer": "Each process runs for a fixed quantum.",
            "session_id": "rem-sess-1",
        },
    )
    assert sub_asg.status_code == 200

    # 2. Boundary rejections (hours_per_week < 1 or > 60, days_per_week < 1 or > 7)
    bad_hours = await client.post(
        f"/api/reminders/{cur_id}/weekly",
        headers=owner_headers,
        json={"hours_per_week": 0.5, "days_per_week": 5},
    )
    assert bad_hours.status_code == 422

    bad_days = await client.post(
        f"/api/reminders/{cur_id}/weekly",
        headers=owner_headers,
        json={"hours_per_week": 6.0, "days_per_week": 8},
    )
    assert bad_days.status_code == 422

    # 3. Adaptive schedule (no fixed duration) + StudyReminderAgent mock success
    reminder_json = json.dumps(
        {
            "weekly_goal": "Master Round Robin Scheduling from syllabus notes.",
            "pace_note": "Lighter 45-min block for normal pace.",
            "schedule": [
                {
                    "day": "Monday",
                    "focus_node_key": "n1",
                    "focus_title": "Round Robin Scheduling",
                    "priority": "active",
                    "duration_minutes": 45,
                    "task_summary": "Trace Round Robin time slicing on two processes.",
                    "source_citation": "Topic Overview",
                }
            ],
            "reminder_tip": "Check quantum size vs turnaround trade-off.",
        }
    )
    app_ref.state.llm_router_override = FailoverCachedLLMRouter(
        providers=[("mock", _ScriptedRouterLLM([reminder_json]))]
    )
    ok = await client.post(
        f"/api/reminders/{cur_id}/weekly",
        headers=owner_headers,
        json={"session_id": "rem-sess-1"},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["agent_name"] == "StudyReminderAgent"
    assert body["student_situation"] == "normal"
    assert body["completed_assignments"] == 1
    assert body["total_minutes"] == 45
    assert body["schedule"][0]["focus_node_key"] == "n1"

    metrics = await client.get("/api/telemetry/metrics/rem-sess-1", headers=owner_headers)
    assert metrics.status_code == 200
    events = metrics.json()["events"]
    assert any(e["agent_name"] == "LearnerProfilerAgent" for e in events)
    assert any(e["agent_name"] == "StudyReminderAgent" for e in events)

    # 4. Provider failure exposes clean error without leaking API secrets
    app_ref.state.llm_router_override = FailoverCachedLLMRouter(
        providers=[("mock", _ScriptedRouterLLM([], fail_all=True))]
    )
    fail_res = await client.post(
        f"/api/reminders/{cur_id}/weekly",
        headers=owner_headers,
        json={"hours_per_week": 60.0, "days_per_week": 7},
    )
    assert fail_res.status_code == 502
    assert "AIzaFAKE" not in fail_res.text
    assert fail_res.json()["error"]["code"] == "LLM_PROVIDER_ERROR"


async def test_reminder_route_adapts_to_multiple_intelligence_levels(
    client: AsyncClient,
) -> None:
    app_ref = client._transport.app  # type: ignore[attr-defined]
    weak_headers = await _register_user(client, "weak_learner@kiet.edu")
    smart_headers = await _register_user(client, "smart_learner@kiet.edu")

    weak_cur_id = await _seed_curriculum(
        client, weak_headers, app_ref, diagnostic_mode="skip_weak"
    )
    smart_cur_id = await _seed_curriculum(
        client, smart_headers, app_ref, diagnostic_mode="skip_intelligent"
    )

    # Hardcoded LLM responses (no live Gemini/Groq calls):
    # - For weak learner, even if LLM outputs 25m, guardrail enforces tight >= 60m.
    # - For intelligent learner, even if LLM outputs 120m, guardrail caps light <= 55m.
    weak_raw = json.dumps(
        {
            "weekly_goal": "Reinforce Round Robin Scheduling fundamentals.",
            "pace_note": "Tight intensive support pace.",
            "schedule": [
                {
                    "day": "Monday",
                    "focus_node_key": "n1",
                    "focus_title": "Round Robin Scheduling",
                    "priority": "remedial",
                    "duration_minutes": 25,
                    "task_summary": "Walk through quantum examples in uploaded notes.",
                    "source_citation": "Topic Overview",
                }
            ],
            "reminder_tip": "Drill time-slice traces before advancing.",
        }
    )
    smart_raw = json.dumps(
        {
            "weekly_goal": "Lightly review Round Robin Scheduling.",
            "pace_note": "Accelerated light-touch pace.",
            "schedule": [
                {
                    "day": "Monday",
                    "focus_node_key": "n1",
                    "focus_title": "Round Robin Scheduling",
                    "priority": "active",
                    "duration_minutes": 120,
                    "task_summary": "Quickly verify edge cases from uploaded notes.",
                    "source_citation": "Topic Overview",
                }
            ],
            "reminder_tip": "Move straight to applied problems.",
        }
    )

    app_ref.state.llm_router_override = FailoverCachedLLMRouter(
        providers=[("mock", _ScriptedRouterLLM([weak_raw]))]
    )
    weak_res = await client.post(
        f"/api/reminders/{weak_cur_id}/weekly", headers=weak_headers, json={}
    )
    assert weak_res.status_code == 200
    assert weak_res.json()["student_situation"] == "weak"
    assert weak_res.json()["schedule"][0]["duration_minutes"] == 60

    app_ref.state.llm_router_override = FailoverCachedLLMRouter(
        providers=[("mock", _ScriptedRouterLLM([smart_raw]))]
    )
    smart_res = await client.post(
        f"/api/reminders/{smart_cur_id}/weekly", headers=smart_headers, json={}
    )
    assert smart_res.status_code == 200
    assert smart_res.json()["student_situation"] == "normal"
    assert smart_res.json()["schedule"][0]["duration_minutes"] == 55

    # Third case: skip_no_profile leaves learner profile empty so StudyReminderAgent fails cleanly
    no_prof_headers = await _register_user(client, "noprofile_learner@kiet.edu")
    no_prof_cur_id = await _seed_curriculum(
        client, no_prof_headers, app_ref, diagnostic_mode="skip_no_profile"
    )
    no_prof_res = await client.post(
        f"/api/reminders/{no_prof_cur_id}/weekly", headers=no_prof_headers, json={}
    )
    assert no_prof_res.status_code == 422
    assert "Missing student profile data" in no_prof_res.json()["error"]["message"]

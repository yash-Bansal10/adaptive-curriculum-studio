from typing import Any

from langgraph.graph import END, START, StateGraph

from app.modules.agents.prompts import (
    build_architect_prompts,
    build_assignment_critic_prompts,
    build_assignment_generator_prompts,
    build_curriculum_critic_prompts,
    build_evaluator_prompts,
    build_profiler_prompts,
    build_study_reminder_prompts,
)
from app.modules.agents.runner import StructuredAgentRunner
from app.modules.agents.state import (
    AssignmentGraphState,
    CriticAuditOutput,
    CurriculumDraftOutput,
    CurriculumGraphState,
    EvaluationDecisionOutput,
    EvaluationGraphState,
    GeneratedAssignmentOutput,
    ProfileAssessmentOutput,
    StudyReminderGraphState,
    WeeklyStudyReminderOutput,
)
from app.modules.telemetry.service import TelemetryService

MAX_CRITIC_REVISIONS = 2


def _summarize_curriculum(draft: dict[str, Any]) -> str:
    nodes = draft.get("nodes", [])
    summary_items = [
        f"{n.get('node_key')}:{n.get('title')} ({n.get('bloom_level')})" for n in nodes
    ]
    return "; ".join(summary_items)


def _summarize_assignment(asg: dict[str, Any]) -> str:
    return f"[{asg.get('assignment_type')}] {str(asg.get('prompt', ''))[:140]}"


def build_curriculum_graph(
    runner: StructuredAgentRunner, telemetry: TelemetryService
) -> Any:
    """Build LangGraph cyclic workflow: Profiler -> Architect <-> Critic."""

    async def profiler_node(state: CurriculumGraphState) -> dict[str, Any]:
        sys_p, usr_p = build_profiler_prompts(
            syllabus_title=state["syllabus_title"],
            diagnostic_qa=state.get("diagnostic_qa", []),
            grounded_context=state["grounded_context"],
        )
        out = await runner.run_structured(
            session_id=state["session_id"],
            agent_name="ProfilerAgent",
            system_prompt=sys_p,
            user_prompt=usr_p,
            output_schema=ProfileAssessmentOutput,
        )
        return {"profile": out.model_dump()}

    async def architect_node(state: CurriculumGraphState) -> dict[str, Any]:
        sys_p, usr_p = build_architect_prompts(
            syllabus_title=state["syllabus_title"],
            profile=state.get("profile", {}),
            grounded_context=state["grounded_context"],
            critic_feedback=state.get("critic_feedback", ""),
        )
        out = await runner.run_structured(
            session_id=state["session_id"],
            agent_name="CurriculumArchitectAgent",
            system_prompt=sys_p,
            user_prompt=usr_p,
            output_schema=CurriculumDraftOutput,
        )
        draft_dict = out.model_dump()
        diffs = list(state.get("critic_diffs", []))
        prev_summary = state.get("previous_draft_summary", "")
        if prev_summary and diffs:
            diffs[-1]["revised_summary"] = _summarize_curriculum(draft_dict)
            await telemetry.emit(
                session_id=state["session_id"],
                agent_name="PedagogicalCriticAgent",
                event_type="critic_diff",
                details=diffs[-1],
            )
        return {"draft": draft_dict, "critic_diffs": diffs}

    async def critic_node(state: CurriculumGraphState) -> dict[str, Any]:
        sys_p, usr_p = build_curriculum_critic_prompts(
            draft=state["draft"],
            grounded_context=state["grounded_context"],
        )
        audit = await runner.run_structured(
            session_id=state["session_id"],
            agent_name="PedagogicalCriticAgent",
            system_prompt=sys_p,
            user_prompt=usr_p,
            output_schema=CriticAuditOutput,
        )
        revision = state.get("revision", 0)
        if audit.approved or revision >= MAX_CRITIC_REVISIONS:
            return {"approved": True}

        rejected_summary = _summarize_curriculum(state["draft"])
        diff_entry = {
            "stage": "curriculum",
            "revision": revision + 1,
            "rejected_summary": rejected_summary,
            "reason": audit.reason,
            "revised_summary": "",
        }
        diffs = [*state.get("critic_diffs", []), diff_entry]
        await telemetry.emit(
            session_id=state["session_id"],
            agent_name="PedagogicalCriticAgent",
            event_type="critic_rejected",
            details=diff_entry,
        )
        return {
            "approved": False,
            "revision": revision + 1,
            "previous_draft_summary": rejected_summary,
            "critic_feedback": f"{audit.reason} {audit.suggested_fix}".strip(),
            "critic_diffs": diffs,
        }

    def route_critic(state: CurriculumGraphState) -> str:
        if state.get("approved") or state.get("revision", 0) > MAX_CRITIC_REVISIONS:
            return END
        return "architect"

    builder = StateGraph(CurriculumGraphState)
    builder.add_node("profiler", profiler_node)
    builder.add_node("architect", architect_node)
    builder.add_node("critic", critic_node)
    builder.add_edge(START, "profiler")
    builder.add_edge("profiler", "architect")
    builder.add_edge("architect", "critic")
    builder.add_conditional_edges("critic", route_critic, {"architect": "architect", END: END})
    return builder.compile()


def build_assignment_graph(
    runner: StructuredAgentRunner, telemetry: TelemetryService
) -> Any:
    """Build LangGraph cyclic workflow: AssignmentGenerator <-> PedagogicalCritic."""

    async def generator_node(state: AssignmentGraphState) -> dict[str, Any]:
        sys_p, usr_p = build_assignment_generator_prompts(
            node_title=state["node_title"],
            node_description=state["node_description"],
            bloom_level=state["bloom_level"],
            requested_type=state["requested_type"],
            grounded_context=state["grounded_context"],
            critic_feedback=state.get("critic_feedback", ""),
        )
        out = await runner.run_structured(
            session_id=state["session_id"],
            agent_name="AssignmentGeneratorAgent",
            system_prompt=sys_p,
            user_prompt=usr_p,
            output_schema=GeneratedAssignmentOutput,
        )
        asg_dict = out.model_dump()
        diffs = list(state.get("critic_diffs", []))
        if state.get("previous_assignment_summary") and diffs:
            diffs[-1]["revised_summary"] = _summarize_assignment(asg_dict)
            await telemetry.emit(
                session_id=state["session_id"],
                agent_name="PedagogicalCriticAgent",
                event_type="critic_diff",
                details=diffs[-1],
            )
        return {"assignment": asg_dict, "critic_diffs": diffs}

    async def critic_node(state: AssignmentGraphState) -> dict[str, Any]:
        sys_p, usr_p = build_assignment_critic_prompts(
            assignment=state["assignment"],
            bloom_level=state["bloom_level"],
            grounded_context=state["grounded_context"],
        )
        audit = await runner.run_structured(
            session_id=state["session_id"],
            agent_name="PedagogicalCriticAgent",
            system_prompt=sys_p,
            user_prompt=usr_p,
            output_schema=CriticAuditOutput,
        )
        revision = state.get("revision", 0)
        if audit.approved or revision >= MAX_CRITIC_REVISIONS:
            return {"approved": True}

        rejected_summary = _summarize_assignment(state["assignment"])
        diff_entry = {
            "stage": "assignment",
            "revision": revision + 1,
            "rejected_summary": rejected_summary,
            "reason": audit.reason,
            "revised_summary": "",
        }
        diffs = [*state.get("critic_diffs", []), diff_entry]
        await telemetry.emit(
            session_id=state["session_id"],
            agent_name="PedagogicalCriticAgent",
            event_type="critic_rejected",
            details=diff_entry,
        )
        return {
            "approved": False,
            "revision": revision + 1,
            "previous_assignment_summary": rejected_summary,
            "critic_feedback": f"{audit.reason} {audit.suggested_fix}".strip(),
            "critic_diffs": diffs,
        }

    def route_critic(state: AssignmentGraphState) -> str:
        if state.get("approved") or state.get("revision", 0) > MAX_CRITIC_REVISIONS:
            return END
        return "generator"

    builder = StateGraph(AssignmentGraphState)
    builder.add_node("generator", generator_node)
    builder.add_node("critic", critic_node)
    builder.add_edge(START, "generator")
    builder.add_edge("generator", "critic")
    builder.add_conditional_edges("critic", route_critic, {"generator": "generator", END: END})
    return builder.compile()


def build_evaluation_graph(
    runner: StructuredAgentRunner, telemetry: TelemetryService
) -> Any:
    """Build LangGraph adaptive evaluation workflow: Evaluator -> AdaptiveReplanner."""

    async def evaluator_node(state: EvaluationGraphState) -> dict[str, Any]:
        sys_p, usr_p = build_evaluator_prompts(
            node_title=state["node_title"],
            assignment_type=state["assignment_type"],
            prompt=state["prompt"],
            rubric=state.get("rubric", []),
            submitted_answer=state["submitted_answer"],
            sandbox_output=state.get("sandbox_output", ""),
            grounded_context=state["grounded_context"],
        )
        out = await runner.run_structured(
            session_id=state["session_id"],
            agent_name="EvaluatorDiagnosticianAgent",
            system_prompt=sys_p,
            user_prompt=usr_p,
            output_schema=EvaluationDecisionOutput,
        )
        eval_dict = out.model_dump()

        # Deterministic guardrail: failed Python sandbox tests cannot pass mastery
        if state.get("sandbox_passed") is False:
            eval_dict["passed"] = False
            eval_dict["score"] = min(float(eval_dict["score"]), 0.45)

        return {"evaluation": eval_dict}

    async def replanner_remedial_node(state: EvaluationGraphState) -> dict[str, Any]:
        ev = state["evaluation"]
        node_key = state["node_key"]
        remedial_key = f"{node_key}_remedial"
        remedial_node = {
            "node_key": remedial_key,
            "title": ev.get("remedial_node_title") or f"Remedial: {state['node_title']}",
            "description": ev.get("remedial_node_description")
            or "Targeted micro-lesson addressing diagnosed misconception.",
            "bloom_level": "Understand",
            "status": "remedial",
            "mastery_score": 0.0,
            "is_remedial": True,
            "source_citation": "Adaptive Remediation",
        }
        remedial_assignment = {
            "node_key": remedial_key,
            "assignment_type": "conceptual",
            "prompt": ev.get("remedial_prompt")
            or f"Explain the core concept behind {state['node_title']} in your own words.",
            "rubric": ev.get("remedial_rubric")
            or ["Clearly states core mechanism", "Avoids prior misconception"],
        }
        await telemetry.emit(
            session_id=state["session_id"],
            agent_name="AdaptiveReplannerAgent",
            event_type="remedial_injected",
            details={
                "after_node": node_key,
                "remedial_node_key": remedial_key,
                "misconception": ev.get("misconception_summary", ""),
            },
        )
        return {
            "action": "inject_remedial",
            "remedial_node": remedial_node,
            "remedial_assignment": remedial_assignment,
        }

    async def replanner_unlock_node(state: EvaluationGraphState) -> dict[str, Any]:
        await telemetry.emit(
            session_id=state["session_id"],
            agent_name="AdaptiveReplannerAgent",
            event_type="node_mastered",
            details={"node_key": state["node_key"], "score": state["evaluation"]["score"]},
        )
        return {"action": "unlock_next", "remedial_node": None, "remedial_assignment": None}

    async def replanner_continue_node(state: EvaluationGraphState) -> dict[str, Any]:
        return {"action": "continue", "remedial_node": None, "remedial_assignment": None}

    def route_after_eval(state: EvaluationGraphState) -> str:
        score = float(state["evaluation"]["score"])
        if score < 0.50:
            return "remedial"
        if score >= 0.85:
            return "unlock"
        return "continue"

    builder = StateGraph(EvaluationGraphState)
    builder.add_node("evaluator", evaluator_node)
    builder.add_node("remedial", replanner_remedial_node)
    builder.add_node("unlock", replanner_unlock_node)
    builder.add_node("continue", replanner_continue_node)

    builder.add_edge(START, "evaluator")
    builder.add_conditional_edges(
        "evaluator",
        route_after_eval,
        {"remedial": "remedial", "unlock": "unlock", "continue": "continue"},
    )
    builder.add_edge("remedial", END)
    builder.add_edge("unlock", END)
    builder.add_edge("continue", END)
    return builder.compile()


_SITUATION_DURATION_BOUNDS: dict[str, tuple[int, int]] = {
    "weak": (60, 120),
    "normal": (30, 55),
    "baseline_fallback": (45, 60),
}


def _ground_reminder_plan(
    raw_plan: dict[str, Any],
    dag_nodes: list[dict[str, Any]],
    days_per_week: int,
    student_situation: str = "normal",
) -> dict[str, Any]:
    """Clamp schedule length/durations by student situation and anchor to real DAG nodes."""
    node_map = {str(n["node_key"]): n for n in dag_nodes}
    fallback_node = next(
        (n for n in dag_nodes if n.get("status") in ("remedial", "active")),
        dag_nodes[0],
    )
    min_mins, max_mins = _SITUATION_DURATION_BOUNDS.get(student_situation, (30, 60))
    grounded_items: list[dict[str, Any]] = []
    for item in list(raw_plan.get("schedule", []))[:days_per_week]:
        matched = node_map.get(str(item.get("focus_node_key", "")), fallback_node)
        citation = str(item.get("source_citation") or "").strip()
        if not citation:
            citation = str(matched.get("source_citation") or "Uploaded Syllabus")
        raw_mins = int(item["duration_minutes"])
        clamped_mins = max(min_mins, min(max_mins, raw_mins))
        priority = (
            "remedial"
            if matched.get("status") == "remedial" and student_situation == "weak"
            else item["priority"]
        )
        grounded_items.append(
            {
                "day": item["day"],
                "focus_node_key": str(matched["node_key"]),
                "focus_title": str(matched["title"]),
                "priority": priority,
                "duration_minutes": clamped_mins,
                "task_summary": str(item["task_summary"]).strip(),
                "source_citation": citation,
            }
        )
    return {
        "weekly_goal": str(raw_plan["weekly_goal"]).strip(),
        "pace_note": str(raw_plan["pace_note"]).strip(),
        "schedule": grounded_items,
        "reminder_tip": str(raw_plan["reminder_tip"]).strip(),
    }


def build_study_reminder_graph(
    runner: StructuredAgentRunner, telemetry: TelemetryService
) -> Any:
    """Build independent LangGraph workflow for StudyReminderAgent."""

    async def reminder_node(state: StudyReminderGraphState) -> dict[str, Any]:
        situation = str(state.get("student_situation") or "normal")
        sys_p, usr_p = build_study_reminder_prompts(
            curriculum_title=state["curriculum_title"],
            hours_per_week=float(state["hours_per_week"]),
            days_per_week=int(state["days_per_week"]),
            learner_profile=state.get("learner_profile", {}),
            dag_nodes=state.get("dag_nodes", []),
            open_misconceptions=state.get("open_misconceptions", []),
            grounded_context=state["grounded_context"],
            student_situation=situation,
        )
        out = await runner.run_structured(
            session_id=state["session_id"],
            agent_name="StudyReminderAgent",
            system_prompt=sys_p,
            user_prompt=usr_p,
            output_schema=WeeklyStudyReminderOutput,
        )
        grounded = _ground_reminder_plan(
            raw_plan=out.model_dump(),
            dag_nodes=state["dag_nodes"],
            days_per_week=int(state["days_per_week"]),
            student_situation=situation,
        )
        await telemetry.emit(
            session_id=state["session_id"],
            agent_name="StudyReminderAgent",
            event_type="study_reminder_generated",
            details={
                "student_situation": situation,
                "days_scheduled": len(grounded["schedule"]),
                "hours_per_week": state["hours_per_week"],
            },
        )
        return {"reminder_plan": grounded}

    builder = StateGraph(StudyReminderGraphState)
    builder.add_node("reminder", reminder_node)
    builder.add_edge(START, "reminder")
    builder.add_edge("reminder", END)
    return builder.compile()

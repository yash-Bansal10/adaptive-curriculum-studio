"use client";

import { useEffect, useRef, useState } from "react";
import { AlertCircle, Code2, HelpCircle, Loader2, Play } from "lucide-react";
import { Segmented } from "@/components/ui/corbel-primitives";
import { EvaluationResultCard } from "@/components/workspace/EvaluationResultCard";
import { ApiRequestError, apiRequest } from "@/lib/api-client";
import type {
  AssignmentDTO,
  AssignmentType,
  DAGNodeDTO,
  EvaluationResponseDTO,
  MisconceptionDTO,
} from "@/types/api";

interface AssignmentRunnerProps {
  curriculumId: string;
  sessionId: string;
  node: DAGNodeDTO;
  assignments: AssignmentDTO[];
  misconceptions: MisconceptionDTO[];
  draftsByAssignment: Record<string, string>;
  onDraftChange: (assignmentId: string, value: string) => void;
  resultsByAssignment: Record<string, EvaluationResponseDTO>;
  hasNextUnlockedNode?: string | null;
  onSelectNode?: (nodeKey: string) => void;
  onAssignmentCreated: (asg: AssignmentDTO) => void;
  onEvaluated: (assignmentId: string, res: EvaluationResponseDTO) => void;
}

function formatAssignmentType(type: AssignmentType): string {
  switch (type) {
    case "python_coding":
      return "Python Coding";
    case "scenario":
      return "Scenario";
    case "conceptual":
      return "Conceptual";
  }
}

export function AssignmentRunner({
  curriculumId,
  sessionId,
  node,
  assignments,
  misconceptions,
  draftsByAssignment,
  onDraftChange,
  resultsByAssignment,
  hasNextUnlockedNode,
  onSelectNode,
  onAssignmentCreated,
  onEvaluated,
}: AssignmentRunnerProps) {
  const nodeAssignments = assignments.filter((a) => a.node_key === node.node_key);
  const nodeMisconceptions = misconceptions.filter(
    (m) => m.node_key === node.node_key && !m.resolved,
  );
  const [selectedId, setSelectedId] = useState<string>("");
  const activeAssignment =
    nodeAssignments.find((a) => a.id === selectedId) ?? nodeAssignments[0] ?? null;

  const [requestedType, setRequestedType] = useState<AssignmentType>("conceptual");
  const [generating, setGenerating] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const answerText = activeAssignment
    ? (draftsByAssignment[activeAssignment.id] ?? activeAssignment.starter_code ?? "")
    : "";
  const lastResult = activeAssignment ? (resultsByAssignment[activeAssignment.id] ?? null) : null;

  useEffect(() => {
    setError(null);
    if (activeAssignment && activeAssignment.id !== selectedId) {
      setSelectedId(activeAssignment.id);
    }
  }, [node.node_key, activeAssignment, selectedId]);

  async function handleGenerate() {
    setError(null);
    setGenerating(true);
    try {
      const created = await apiRequest<AssignmentDTO>("/api/assignments/generate", {
        method: "POST",
        body: JSON.stringify({
          curriculum_id: curriculumId,
          node_key: node.node_key,
          assignment_type: requestedType,
          session_id: sessionId,
        }),
      });
      onAssignmentCreated(created);
      setSelectedId(created.id);
    } catch (err) {
      setError(
        err instanceof ApiRequestError
          ? err.message
          : "Failed to generate assignment for this module.",
      );
    } finally {
      setGenerating(false);
    }
  }

  async function submitEvaluation() {
    if (!activeAssignment || !answerText.trim() || submitting) return;
    setError(null);
    setSubmitting(true);
    try {
      const res = await apiRequest<EvaluationResponseDTO>(
        `/api/assignments/${activeAssignment.id}/submit`,
        {
          method: "POST",
          body: JSON.stringify({
            submitted_answer: answerText,
            session_id: sessionId,
          }),
        },
      );
      onEvaluated(activeAssignment.id, res);
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : "Failed to evaluate submission.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    void submitEvaluation();
  }

  function handleTextareaKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (!activeAssignment) return;
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      void submitEvaluation();
      return;
    }
    if (e.key === "Tab" && activeAssignment.assignment_type === "python_coding") {
      e.preventDefault();
      const target = e.currentTarget;
      const start = target.selectionStart;
      const end = target.selectionEnd;
      const nextValue = `${answerText.slice(0, start)}    ${answerText.slice(end)}`;
      onDraftChange(activeAssignment.id, nextValue);
      window.requestAnimationFrame(() => {
        if (textareaRef.current) {
          textareaRef.current.selectionStart = start + 4;
          textareaRef.current.selectionEnd = start + 4;
        }
      });
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Segmented
          small
          label="Assignment type"
          items={[
            { id: "conceptual", label: "Conceptual" },
            { id: "scenario", label: "Scenario" },
            { id: "python_coding", label: "Python Sandbox" },
          ]}
          value={requestedType}
          onChange={setRequestedType}
        />

        <button
          type="button"
          disabled={generating || node.status === "locked"}
          onClick={() => void handleGenerate()}
          className={activeAssignment ? "cb-btn h-9 px-4 text-xs" : "cb-btn cb-btn-ink h-9 px-4 text-xs"}
        >
          {generating && (
            <Loader2 className="w-3.5 h-3.5 animate-spin" strokeWidth={2} aria-hidden="true" />
          )}
          {generating
            ? "Generating Quality-Checked Task..."
            : activeAssignment
              ? "Generate New Variant"
              : "Generate Assignment"}
        </button>
      </div>

      {node.status === "locked" && (
        <div
          role="status"
          className="rounded-[16px] bg-stone px-4 py-3 text-xs text-inkMuted shadow-[inset_0_0_0_1px_var(--cb-line)]"
        >
          This module is locked by prerequisite dependencies. Complete upstream modules (&ge; 85%
          mastery) to unlock it.
        </div>
      )}

      {nodeMisconceptions.length > 0 && (
        <div className="rounded-[16px] bg-[var(--cb-warn-soft)] px-4 py-3 space-y-1 text-xs text-[var(--cb-warn)]">
          <div className="font-semibold">Recorded Focus Areas for This Module</div>
          <ul className="list-disc list-inside space-y-0.5">
            {nodeMisconceptions.map((m) => (
              <li key={m.id}>{m.summary}</li>
            ))}
          </ul>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-[14px] bg-[var(--cb-down-soft)] px-4 py-3 text-xs font-medium text-[var(--cb-down)]"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={1.75} aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {!activeAssignment ? (
        <div
          role="status"
          className="rounded-[18px] border border-dashed border-controlBorder p-6 text-xs text-inkMuted leading-relaxed"
        >
          No task generated for <strong className="text-ink">{node.title}</strong> yet. Choose a
          format above and click <strong className="text-ink">Generate Assignment</strong> to
          create a quality-checked exercise grounded in your syllabus.
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="rounded-[18px] bg-shellSurface p-5 space-y-3 shadow-[inset_0_0_0_1px_var(--cb-line)]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 font-mono text-xs font-semibold uppercase text-inkMuted">
                <Code2 className="w-3.5 h-3.5 text-signal" strokeWidth={1.75} aria-hidden="true" />
                {formatAssignmentType(activeAssignment.assignment_type)} &middot; Quality Checked
              </span>
              {nodeAssignments.length > 1 && (
                <select
                  aria-label="Select task version"
                  value={activeAssignment.id}
                  onChange={(e) => setSelectedId(e.target.value)}
                  className="cb-input w-auto h-8 py-0 px-3 text-xs rounded-full"
                >
                  {nodeAssignments.map((a, idx) => (
                    <option key={a.id} value={a.id}>
                      Task #{idx + 1} ({formatAssignmentType(a.assignment_type)})
                    </option>
                  ))}
                </select>
              )}
            </div>

            <p className="text-sm text-ink leading-relaxed max-w-prose break-words">
              {activeAssignment.prompt}
            </p>

            {activeAssignment.rubric.length > 0 && (
              <div className="pt-3 border-t border-hairline">
                <span className="block font-mono text-xs uppercase tracking-wider text-inkMuted mb-1.5">
                  Grading Rubric
                </span>
                <ul className="space-y-1 text-xs text-inkMuted list-disc list-inside">
                  {activeAssignment.rubric.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          <div>
            <label htmlFor="studentAnswer" className="block text-xs font-semibold text-inkMuted mb-1.5">
              {activeAssignment.assignment_type === "python_coding"
                ? "Python Solution (Press Tab to indent, Ctrl/Cmd+Enter to submit)"
                : "Your Answer (Press Ctrl/Cmd+Enter to submit)"}
            </label>
            <textarea
              ref={textareaRef}
              id="studentAnswer"
              required
              rows={activeAssignment.assignment_type === "python_coding" ? 8 : 5}
              value={answerText}
              onChange={(e) => onDraftChange(activeAssignment.id, e.target.value)}
              onKeyDown={handleTextareaKeyDown}
              placeholder={
                activeAssignment.assignment_type === "python_coding"
                  ? "def solve(...):"
                  : "Write a clear explanation..."
              }
              className={`cb-input ${
                activeAssignment.assignment_type === "python_coding" ? "font-mono text-xs" : "text-sm"
              }`}
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <button
              type="submit"
              disabled={submitting || !answerText.trim()}
              className="cb-btn cb-btn-ink h-10 px-5 text-xs"
            >
              {submitting ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" strokeWidth={2} aria-hidden="true" />
              ) : (
                <Play className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
              )}
              {submitting ? "Evaluating & Updating Path..." : "Submit & Evaluate"}
            </button>

            <details className="text-xs text-inkMuted">
              <summary className="inline-flex items-center gap-1.5 cursor-pointer hover:text-ink list-none font-semibold">
                <HelpCircle className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
                Grading &amp; Sandbox Rules
              </summary>
              <div className="mt-2 rounded-[16px] bg-stone p-3.5 text-xs text-ink max-w-md space-y-1 shadow-[inset_0_0_0_1px_var(--cb-line)]">
                <p>
                  <strong>Mastery threshold:</strong> Scoring &ge; 85% marks this module mastered
                  and unlocks dependent nodes. Lower scores may inject a targeted remedial module.
                </p>
                <p>
                  <strong>Python sandbox:</strong> AST-allowlisted standard libraries only (e.g.{" "}
                  <code>math</code>, <code>collections</code>, <code>itertools</code>,{" "}
                  <code>re</code>, <code>json</code>). File, network, and OS imports are blocked.
                </p>
              </div>
            </details>
          </div>
        </form>
      )}

      {lastResult && (
        <EvaluationResultCard
          result={lastResult}
          hasNextUnlockedNode={hasNextUnlockedNode}
          onSelectNode={onSelectNode}
        />
      )}
    </div>
  );
}

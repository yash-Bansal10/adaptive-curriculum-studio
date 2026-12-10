"use client";

import { AlertCircle, ArrowRight, CheckCircle2, Sparkles, Terminal } from "lucide-react";
import type { EvaluationResponseDTO } from "@/types/api";

interface EvaluationResultCardProps {
  result: EvaluationResponseDTO;
  hasNextUnlockedNode?: string | null;
  onSelectNode?: (nodeKey: string) => void;
}

function formatActionLabel(action: string): string {
  switch (action) {
    case "inject_remedial":
      return "Remedial Branch Added";
    case "unlock_next":
      return "Next Module Unlocked";
    case "continue":
      return "Keep Practicing";
    default:
      return action.replace(/_/g, " ");
  }
}

export function EvaluationResultCard({
  result,
  hasNextUnlockedNode,
  onSelectNode,
}: EvaluationResultCardProps) {
  const remedialNode = result.injected_remedial_node;

  return (
    <div
      role="status"
      aria-live="polite"
      className={`rounded-[18px] p-4 space-y-3 shadow-[inset_0_0_0_1px_var(--cb-line)] ${
        result.evaluation.passed
          ? "bg-[var(--cb-up-soft)]/75"
          : "bg-[var(--cb-warn-soft)]/80"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-ink">
          {result.evaluation.passed ? (
            <CheckCircle2
              className="w-4 h-4 text-[var(--cb-up)] shrink-0"
              strokeWidth={1.75}
              aria-hidden="true"
            />
          ) : (
            <AlertCircle
              className="w-4 h-4 text-[var(--cb-warn)] shrink-0"
              strokeWidth={1.75}
              aria-hidden="true"
            />
          )}
          <span>
            Score:{" "}
            <span className="tabular-nums">{Math.round(result.evaluation.score * 100)}%</span>{" "}
            ({result.evaluation.passed ? "Passed" : "Needs Remediation"})
          </span>
        </div>
        <span className="text-xs font-mono px-2.5 py-0.5 rounded-full bg-surface text-ink shadow-[inset_0_0_0_1px_var(--cb-line)]">
          {formatActionLabel(result.evaluation.action)}
        </span>
      </div>

      <p className="text-xs text-ink leading-relaxed break-words">{result.evaluation.feedback}</p>

      {result.attempt.sandbox_output && (
        <div className="rounded-[14px] bg-surface p-3 space-y-1 shadow-[inset_0_0_0_1px_var(--cb-line)]">
          <div className="flex items-center gap-1.5 text-xs font-mono text-inkMuted">
            <Terminal className="w-3.5 h-3.5 shrink-0" strokeWidth={1.75} aria-hidden="true" />
            Sandbox Output
          </div>
          <pre className="text-xs font-mono text-ink whitespace-pre-wrap overflow-x-auto break-words">
            {result.attempt.sandbox_output}
          </pre>
        </div>
      )}

      {result.diagnosed_misconception && (
        <div className="rounded-[14px] bg-surface p-3 text-xs text-ink space-y-1 shadow-[inset_0_0_0_1px_var(--cb-line)]">
          <div className="font-semibold break-words text-[var(--cb-warn)]">
            Misconception Diagnosed: {result.diagnosed_misconception.summary}
          </div>
          <p className="text-inkMuted break-words">{result.diagnosed_misconception.root_cause}</p>
        </div>
      )}

      {remedialNode && (
        <div className="rounded-[14px] border border-dashed border-[var(--cb-warn)] bg-surface px-3.5 py-2.5 text-xs text-ink flex flex-wrap items-center justify-between gap-2">
          <span className="break-words">
            Added remedial branch: <strong>{remedialNode.title}</strong>.
          </span>
          {onSelectNode && (
            <button
              type="button"
              onClick={() => onSelectNode(remedialNode.node_key)}
              className="cb-btn h-8 px-3 text-xs"
            >
              <Sparkles
                className="w-3.5 h-3.5 text-[var(--cb-warn)]"
                strokeWidth={1.75}
                aria-hidden="true"
              />
              Open Remedial Module
            </button>
          )}
        </div>
      )}

      {result.evaluation.passed && hasNextUnlockedNode && onSelectNode && (
        <div className="pt-1 flex justify-end">
          <button
            type="button"
            onClick={() => onSelectNode(hasNextUnlockedNode)}
            className="cb-btn cb-btn-ink h-9 px-4 text-xs"
          >
            Continue to Next Module
            <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
          </button>
        </div>
      )}
    </div>
  );
}

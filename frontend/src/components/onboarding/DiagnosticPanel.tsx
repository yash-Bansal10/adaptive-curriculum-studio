"use client";

import { useState } from "react";
import { ArrowRight, HelpCircle, Loader2, X } from "lucide-react";
import type { DiagnosticQuestionItem, TelemetryEventDTO } from "@/types/api";

export type DiagnosticSkipMode =
  | "standard"
  | "skip_weak"
  | "skip_intelligent"
  | "skip_no_profile";

interface DiagnosticPanelProps {
  questions: DiagnosticQuestionItem[];
  submitting: boolean;
  liveEvents: TelemetryEventDTO[];
  onSubmit: (
    answers: { question_id: string; question: string; answer: string }[],
    mode?: DiagnosticSkipMode,
  ) => void;
  onCancel?: () => void;
}

export function DiagnosticPanel({
  questions,
  submitting,
  liveEvents,
  onSubmit,
  onCancel,
}: DiagnosticPanelProps) {
  const [answers, setAnswers] = useState<Record<string, string>>({});

  function handleFormSubmit(e: React.FormEvent) {
    e.preventDefault();
    onSubmit(
      questions.map((q) => ({
        question_id: q.id,
        question: q.question,
        answer: (answers[q.id] ?? "").trim() || "I am not familiar with this concept yet.",
      })),
      "standard",
    );
  }

  function handleSkipWeak() {
    onSubmit(
      questions.map((q) => ({
        question_id: q.id,
        question: q.question,
        answer: "Skip diagnostic: treat as weak learner starting from foundational baseline.",
      })),
      "skip_weak",
    );
  }

  function handleSkipIntelligent() {
    onSubmit(
      questions.map((q) => ({
        question_id: q.id,
        question: q.question,
        answer:
          "Skip diagnostic: treat as intelligent learner who already understands core concepts.",
      })),
      "skip_intelligent",
    );
  }

  function handleSkipNoProfile() {
    onSubmit(
      questions.map((q) => ({
        question_id: q.id,
        question: q.question,
        answer: "Skip diagnostic without passing student profile data.",
      })),
      "skip_no_profile",
    );
  }

  return (
    <form onSubmit={handleFormSubmit} className="space-y-5">
      <div className="pb-3 border-b border-hairline flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-ink">Baseline Diagnostic Check</h2>
          <p className="text-xs text-inkMuted mt-0.5 max-w-prose">
            Three questions synthesized from your uploaded syllabus. Blank answers automatically
            submit as &ldquo;Not familiar yet&rdquo; to schedule foundational lessons first.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={submitting}
            onClick={handleSkipWeak}
            className="cb-btn h-8 px-3 text-xs"
          >
            Skip as Weak (Foundational)
          </button>
          <button
            type="button"
            disabled={submitting}
            onClick={handleSkipIntelligent}
            className="cb-btn cb-btn-ink h-8 px-3 text-xs"
          >
            Skip as Intelligent (Accelerated)
          </button>
          <button
            type="button"
            disabled={submitting}
            onClick={handleSkipNoProfile}
            className="cb-btn h-8 px-3 text-xs border border-[var(--cb-down)]/40 text-[var(--cb-down)]"
          >
            Skip (No Profile · Failure Demo)
          </button>
        </div>
      </div>

      <div className="space-y-3">
        {questions.map((q, idx) => (
          <div
            key={q.id}
            className="rounded-[18px] bg-shellSurface p-4 space-y-2.5 shadow-[inset_0_0_0_1px_var(--cb-line)]"
          >
            <label htmlFor={`diag-${q.id}`} className="block text-sm font-semibold text-ink">
              <span className="inline-flex items-center justify-center h-5 px-2 rounded-full bg-[var(--cb-primary-soft)] text-[var(--cb-primary-ink)] font-mono text-xs mr-2">
                0{idx + 1}
              </span>
              {q.question}
            </label>
            {q.hint && (
              <p className="flex items-center gap-1.5 text-xs text-inkMuted">
                <HelpCircle
                  className="w-3.5 h-3.5 text-inkMuted shrink-0"
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                Hint: {q.hint}
              </p>
            )}
            <textarea
              id={`diag-${q.id}`}
              rows={2}
              value={answers[q.id] ?? ""}
              onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
              placeholder="Write your current understanding (or leave blank if unfamiliar)..."
              className="cb-input text-sm"
            />
          </div>
        ))}
      </div>

      {submitting && (
        <div
          role="status"
          aria-live="polite"
          className="rounded-[16px] bg-stone p-4 space-y-2 shadow-[inset_0_0_0_1px_var(--cb-line)]"
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs font-semibold text-ink">
              <Loader2
                className="w-3.5 h-3.5 text-signal animate-spin"
                strokeWidth={2}
                aria-hidden="true"
              />
              <span>Building and auditing your adaptive learning graph...</span>
            </div>
            {onCancel && (
              <button type="button" onClick={onCancel} className="cb-btn h-7 px-2.5 text-xs">
                <X className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
                Cancel
              </button>
            )}
          </div>
          {liveEvents.length > 0 && (
            <ul className="space-y-1 text-xs font-mono text-inkMuted">
              {liveEvents.slice(-3).map((ev, idx) => (
                <li key={`${ev.timestamp}-${idx}`}>
                  &gt; {ev.agent_name}: {ev.event_type}
                  {ev.provider ? ` [${ev.provider}]` : ""}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="flex items-center justify-end gap-3">
        <button type="submit" disabled={submitting} className="cb-btn cb-btn-ink h-10 px-5 text-sm">
          <span>{submitting ? "Generating Skill-Tree DAG..." : "Generate Adaptive Curriculum"}</span>
          <ArrowRight className="w-4 h-4" strokeWidth={1.75} aria-hidden="true" />
        </button>
      </div>
    </form>
  );
}

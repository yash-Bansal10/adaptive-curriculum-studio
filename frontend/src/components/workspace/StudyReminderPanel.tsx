"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, ArrowRight, CalendarClock, Loader2, RefreshCw, Sparkles } from "lucide-react";
import { GlassPane } from "@/components/ui/corbel-primitives";
import { ApiRequestError, apiRequest } from "@/lib/api-client";
import type { WeeklyReminderResponseDTO } from "@/types/api";

interface StudyReminderPanelProps {
  curriculumId: string;
  sessionId: string;
  plan?: WeeklyReminderResponseDTO | null;
  onPlanChange?: (plan: WeeklyReminderResponseDTO | null) => void;
  onPracticeNode: (nodeKey: string) => void;
}

function reminderStorageKey(curriculumId: string): string {
  return `adaptive_study_reminder_v2_${curriculumId}`;
}

const PRIORITY_STYLES: Record<"remedial" | "active" | "review", string> = {
  remedial: "bg-[var(--cb-warn-soft)] text-[var(--cb-warn)]",
  active: "bg-[var(--cb-primary-soft)] text-[var(--cb-primary-ink)]",
  review: "bg-[var(--cb-up-soft)] text-[var(--cb-up)]",
};

const SITUATION_META: Record<
  WeeklyReminderResponseDTO["student_situation"],
  { label: string; style: string }
> = {
  weak: {
    label: "Weak / Remedial · Tight Intensive Schedule",
    style: "bg-[var(--cb-warn-soft)] text-[var(--cb-warn)]",
  },
  normal: {
    label: "Normal Pace · Light Sustainable Schedule",
    style: "bg-[var(--cb-up-soft)] text-[var(--cb-up)]",
  },
  baseline_fallback: {
    label: "Missing Profile · Baseline Fallback",
    style: "bg-stone text-inkMuted",
  },
};

export function StudyReminderPanel({
  curriculumId,
  sessionId,
  plan: controlledPlan,
  onPlanChange,
  onPracticeNode,
}: StudyReminderPanelProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [internalPlan, setInternalPlan] = useState<WeeklyReminderResponseDTO | null>(null);
  const onPlanChangeRef = useRef(onPlanChange);
  onPlanChangeRef.current = onPlanChange;
  const autoTriggeredRef = useRef(false);

  const plan = controlledPlan !== undefined ? controlledPlan : internalPlan;

  const setPlan = useCallback((next: WeeklyReminderResponseDTO | null) => {
    setInternalPlan(next);
    onPlanChangeRef.current?.(next);
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;
    try {
      const raw = window.localStorage.getItem(reminderStorageKey(curriculumId));
      if (!raw) return;
      const saved = JSON.parse(raw) as WeeklyReminderResponseDTO;
      if (saved && Array.isArray(saved.schedule)) {
        setInternalPlan(saved);
        onPlanChangeRef.current?.(saved);
      }
    } catch {
      // Ignore corrupt browser cache and allow fresh schedule generation.
    }
  }, [curriculumId]);

  const generateAdaptiveSchedule = useCallback(async () => {
    setError(null);
    setLoading(true);
    try {
      const res = await apiRequest<WeeklyReminderResponseDTO>(
        `/api/reminders/${encodeURIComponent(curriculumId)}/weekly`,
        {
          method: "POST",
          body: JSON.stringify({ session_id: sessionId }),
        },
      );
      setPlan(res);
      if (typeof window !== "undefined") {
        try {
          window.localStorage.setItem(reminderStorageKey(curriculumId), JSON.stringify(res));
        } catch {
          // Ignore storage quota issues.
        }
      }
    } catch (err) {
      setError(
        err instanceof ApiRequestError
          ? err.message
          : "Unable to generate a weekly study reminder schedule right now.",
      );
    } finally {
      setLoading(false);
    }
  }, [curriculumId, sessionId, setPlan]);

  useEffect(() => {
    if (plan || loading || autoTriggeredRef.current) return;
    autoTriggeredRef.current = true;
    void generateAdaptiveSchedule();
  }, [plan, loading, generateAdaptiveSchedule]);

  const situationBadge = plan ? SITUATION_META[plan.student_situation] : null;

  return (
    <GlassPane delay={0.12} className="space-y-4" aria-label="Weekly Study Reminder Agent">
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-hairline">
        <div className="flex items-center gap-2">
          <CalendarClock className="w-4 h-4 text-signal" strokeWidth={1.75} aria-hidden="true" />
          <div>
            <h2 className="text-[15px] font-semibold text-ink">
              Weekly Study Reminder Agent
            </h2>
            <p className="text-xs text-inkMuted">
              Adapts automatically from LearnerProfilerAgent (diagnostic &amp; assignments) and uploaded PDFs.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="font-mono text-xs px-2.5 py-0.5 rounded-full bg-stone text-inkMuted">
            StudyReminderAgent
          </span>
          <button
            type="button"
            onClick={() => void generateAdaptiveSchedule()}
            disabled={loading}
            className="cb-btn cb-btn-ink h-8 px-3 text-xs"
          >
            {loading ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" strokeWidth={2} aria-hidden="true" />
            ) : plan ? (
              <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
            ) : (
              <Sparkles className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
            )}
            {loading
              ? "Calibrating..."
              : plan
                ? "Recalibrate Schedule"
                : "Generate Adaptive Schedule"}
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-[14px] bg-[var(--cb-down-soft)] px-3.5 py-2.5 text-xs font-medium text-[var(--cb-down)]"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={1.75} aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {plan && (
        <div className="space-y-3">
          <div className="rounded-[16px] bg-shellSurface p-3.5 shadow-[inset_0_0_0_1px_var(--cb-line)] space-y-1.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-ink">{plan.weekly_goal}</span>
              <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
                {situationBadge && (
                  <span className={`px-2 py-0.5 rounded-full font-semibold ${situationBadge.style}`}>
                    {situationBadge.label}
                  </span>
                )}
                <span className="px-2 py-0.5 rounded-full bg-stone text-ink font-semibold">
                  {plan.schedule.length} days &middot; {plan.total_minutes} min
                </span>
              </div>
            </div>
            <p className="text-xs text-inkMuted">{plan.pace_note}</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
            {plan.schedule.map((block) => (
              <div
                key={`${block.day}-${block.focus_node_key}`}
                className="rounded-[16px] bg-shellSurface p-3.5 flex flex-col justify-between gap-2.5 shadow-[inset_0_0_0_1px_var(--cb-line)] text-xs"
              >
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2 font-mono">
                    <span className="font-semibold text-ink">{block.day}</span>
                    <span
                      className={`px-2 py-0.5 rounded-full uppercase text-[10px] font-semibold ${PRIORITY_STYLES[block.priority]}`}
                    >
                      {block.priority} &middot; {block.duration_minutes}m
                    </span>
                  </div>
                  <div className="font-semibold text-ink leading-snug">{block.focus_title}</div>
                  <p className="text-inkMuted leading-relaxed">{block.task_summary}</p>
                </div>
                <div className="flex items-center justify-between gap-2 pt-2 border-t border-hairline">
                  <span className="font-mono text-[10px] text-inkMuted truncate">
                    {block.source_citation}
                  </span>
                  <button
                    type="button"
                    onClick={() => onPracticeNode(block.focus_node_key)}
                    className="inline-flex items-center gap-1 text-[11px] font-semibold text-signalHover hover:underline shrink-0"
                  >
                    <span>Practice</span>
                    <ArrowRight className="w-3 h-3" strokeWidth={2} aria-hidden="true" />
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="rounded-[14px] bg-[var(--cb-sea-soft)] px-3.5 py-2.5 text-xs text-[var(--cb-sea)]">
            <strong>Study Reminder Tip:</strong> {plan.reminder_tip}
          </div>
        </div>
      )}
    </GlassPane>
  );
}

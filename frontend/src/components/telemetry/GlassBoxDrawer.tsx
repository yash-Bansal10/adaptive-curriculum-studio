"use client";

import { Activity, GitCompare, RefreshCw } from "lucide-react";
import { CountUp, GlassPane, KpiTile, RiseTitle } from "@/components/ui/corbel-primitives";
import type { CriticDiffDTO, SessionMetricsDTO, TelemetryEventDTO } from "@/types/api";

export type StreamStatus = "connecting" | "live" | "disconnected" | "error";

interface GlassBoxDrawerProps {
  events: TelemetryEventDTO[];
  metrics: SessionMetricsDTO | null;
  criticDiffs: CriticDiffDTO[];
  streamStatus: StreamStatus;
  streamError: string | null;
  onReconnect: () => void;
  layout?: "drawer" | "full";
}

const PIPELINE_STAGES = [
  { id: "ProfilerAgent", label: "Profile" },
  { id: "CurriculumArchitectAgent", label: "Plan" },
  { id: "PedagogicalCriticAgent", label: "Critic" },
  { id: "AssignmentGeneratorAgent", label: "Task" },
  { id: "EvaluatorDiagnosticianAgent", label: "Grade" },
] as const;

function renderStreamBadge(status: StreamStatus) {
  switch (status) {
    case "live":
      return (
        <span className="inline-flex items-center gap-1.5 font-mono text-xs uppercase tracking-wider px-2.5 py-1 rounded-full bg-[var(--cb-up-soft)] text-[var(--cb-up)] font-semibold">
          <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
          Live
        </span>
      );
    case "connecting":
      return (
        <span className="font-mono text-xs uppercase tracking-wider px-2.5 py-1 rounded-full bg-stone text-inkMuted font-semibold">
          Connecting
        </span>
      );
    case "disconnected":
      return (
        <span className="font-mono text-xs uppercase tracking-wider px-2.5 py-1 rounded-full bg-[var(--cb-warn-soft)] text-[var(--cb-warn)] font-semibold">
          Disconnected
        </span>
      );
    case "error":
      return (
        <span className="font-mono text-xs uppercase tracking-wider px-2.5 py-1 rounded-full bg-[var(--cb-down-soft)] text-[var(--cb-down)] font-semibold">
          Stream Error
        </span>
      );
  }
}

export function GlassBoxDrawer({
  events,
  metrics,
  criticDiffs,
  streamStatus,
  streamError,
  onReconnect,
  layout = "drawer",
}: GlassBoxDrawerProps) {
  const isFull = layout === "full";
  const mergedEvents = events.length > 0 ? events : (metrics?.events ?? []);

  function getStageState(agentId: string): "idle" | "running" | "done" | "revised" {
    const matches = mergedEvents.filter((e) => e.agent_name === agentId);
    if (matches.length === 0) return "idle";
    const latest = matches[matches.length - 1];
    if (latest.event_type === "started") return "running";
    if (latest.event_type === "critic_rejected" || latest.event_type === "critic_diff") {
      return "revised";
    }
    return "done";
  }

  return (
    <GlassPane
      aria-label="Agent Telemetry Drawer"
      className={`flex flex-col gap-5 h-full ${isFull ? "p-5 sm:p-6" : "p-4"}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-hairline">
        <div className="flex items-center gap-2.5">
          <span className="grid h-8 w-8 place-items-center rounded-[10px] bg-[var(--cb-primary-soft)] text-[var(--cb-primary-ink)]">
            <Activity className="w-4 h-4" strokeWidth={1.75} aria-hidden="true" />
          </span>
          {isFull ? (
            <RiseTitle text="Execution Logs & Agent Telemetry" className="text-lg sm:text-xl" />
          ) : (
            <h2 className="text-sm font-semibold text-ink">Glass-Box Agent Telemetry</h2>
          )}
        </div>

        <div className="flex items-center gap-2">
          {renderStreamBadge(streamStatus)}
          {(streamStatus === "disconnected" || streamStatus === "error") && (
            <button type="button" onClick={onReconnect} className="cb-btn h-8 px-3 text-xs">
              <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
              Reconnect
            </button>
          )}
        </div>
      </div>

      {streamError && (
        <div
          role="status"
          className="rounded-[14px] bg-[var(--cb-warn-soft)] px-4 py-2.5 text-xs font-medium text-[var(--cb-warn)]"
        >
          {streamError}
        </div>
      )}

      {metrics && (
        <div className={`grid grid-cols-2 ${isFull ? "xl:grid-cols-4" : ""} gap-3`}>
          <KpiTile
            tone="sky"
            label="LLM Calls"
            value={<CountUp value={metrics.total_calls} />}
            sublabel="Structured JSON turns"
            delay={0.04}
          />
          <KpiTile
            tone="coral"
            label="Critic Catches"
            value={<CountUp value={Math.max(metrics.critic_rejections, criticDiffs.length)} />}
            sublabel="Self-correction revisions"
            delay={0.08}
          />
          <KpiTile
            tone="mint"
            label="SQLite Cache Hits"
            value={<CountUp value={metrics.cache_hits} />}
            sublabel="Zero-cost repeat calls"
            delay={0.12}
          />
          <KpiTile
            tone="lemon"
            label="Avg Latency"
            value={<CountUp value={metrics.avg_latency_ms} format={(n) => `${Math.round(n)} ms`} />}
            sublabel="Measured response time"
            delay={0.16}
          />
        </div>
      )}

      <div className="rounded-[18px] bg-shellSurface p-4 shadow-[inset_0_0_0_1px_var(--cb-line)]">
        <div className="font-mono text-xs uppercase tracking-wider text-inkMuted mb-3">
          LangGraph Pipeline State
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
          {PIPELINE_STAGES.map((stage) => {
            const st = getStageState(stage.id);
            const dotClass =
              st === "running"
                ? "bg-signal animate-pulse"
                : st === "revised"
                  ? "bg-[var(--cb-warn)]"
                  : st === "done"
                    ? "bg-[var(--cb-up)]"
                    : "bg-controlBorder";
            const statusText =
              st === "running"
                ? "LIVE"
                : st === "revised"
                  ? "REVISED"
                  : st === "done"
                    ? "DONE"
                    : "IDLE";
            return (
              <div
                key={stage.id}
                className="flex flex-col items-center gap-1 py-2.5 px-2 rounded-[14px] bg-surface shadow-[inset_0_0_0_1px_var(--cb-line)]"
              >
                <span className={`w-2.5 h-2.5 rounded-full ${dotClass}`} aria-hidden="true" />
                <span className="text-xs font-semibold text-ink">{stage.label}</span>
                <span className="font-mono text-xs text-inkMuted">{statusText}</span>
              </div>
            );
          })}
        </div>
      </div>

      <div className={isFull ? "grid grid-cols-1 lg:grid-cols-12 gap-5 flex-1 min-h-0" : "space-y-4"}>
        <div className={`space-y-2.5 ${isFull ? "lg:col-span-5" : ""}`}>
          <div className="flex items-center gap-1.5 text-xs font-semibold text-ink">
            <GitCompare className="w-3.5 h-3.5 text-signal" strokeWidth={1.75} aria-hidden="true" />
            Pedagogical Critic Self-Corrections
          </div>
          {criticDiffs.length === 0 ? (
            <div className="rounded-[16px] bg-shellSurface px-4 py-3 text-xs text-inkMuted shadow-[inset_0_0_0_1px_var(--cb-line)]">
              Passed Critic on 1st pass (0 revisions).
            </div>
          ) : (
            <div className={`space-y-2.5 overflow-y-auto pr-1 ${isFull ? "max-h-[500px]" : "max-h-52"}`}>
              {criticDiffs.map((d, idx) => (
                <div
                  key={idx}
                  className="rounded-[16px] bg-[var(--cb-warn-soft)]/70 p-3.5 text-xs space-y-1.5 shadow-[inset_0_0_0_1px_var(--cb-line)]"
                >
                  <div className="font-semibold text-[var(--cb-warn)] break-words">
                    Rev {d.revision} ({d.stage}): {d.reason}
                  </div>
                  <div className="text-[var(--cb-down)] break-words">
                    <span className="font-mono uppercase text-xs font-semibold">Before: </span>
                    {d.rejected_summary}
                  </div>
                  {d.revised_summary && (
                    <div className="text-[var(--cb-up)] break-words">
                      <span className="font-mono uppercase text-xs font-semibold">After: </span>
                      {d.revised_summary}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className={`flex-1 min-h-0 flex flex-col ${isFull ? "lg:col-span-7" : ""}`}>
          <div className="font-mono text-xs uppercase tracking-wider text-inkMuted mb-2.5">
            Execution Trace Log
          </div>
          {mergedEvents.length === 0 ? (
            <div className="rounded-[16px] border border-dashed border-controlBorder p-4 text-xs text-inkMuted">
              Generate an assignment, evaluate an answer, or open slides to inspect live SSE agent
              handoffs.
            </div>
          ) : (
            <ul
              className={`divide-y divide-hairline rounded-[18px] bg-shellSurface overflow-y-auto font-mono text-xs shadow-[inset_0_0_0_1px_var(--cb-line)] ${
                isFull ? "max-h-[520px]" : "max-h-80"
              }`}
            >
              {[...mergedEvents].reverse().map((ev, idx) => (
                <li key={`${ev.timestamp}-${idx}`} className="px-3.5 py-2.5 space-y-0.5 hover:bg-stone/40 transition-colors">
                  <div className="flex items-center justify-between gap-2 text-ink">
                    <span className="font-semibold truncate">{ev.agent_name}</span>
                    <span className="text-signalHover shrink-0">{ev.event_type}</span>
                  </div>
                  <div className="flex items-center justify-between text-xs text-inkMuted">
                    <span>
                      {ev.provider ? `provider=${ev.provider}` : "orchestration"}
                      {ev.cached ? " · cached" : ""}
                    </span>
                    {ev.latency_ms > 0 && <span className="tabular-nums">{ev.latency_ms}ms</span>}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </GlassPane>
  );
}

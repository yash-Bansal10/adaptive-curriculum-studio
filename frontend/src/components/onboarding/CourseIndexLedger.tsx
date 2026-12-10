"use client";

import Link from "next/link";
import { AlertCircle, ArrowUpRight } from "lucide-react";
import { GlassPane } from "@/components/ui/corbel-primitives";
import type { CurriculumDAGDTO } from "@/types/api";

interface CourseIndexLedgerProps {
  curricula: CurriculumDAGDTO[];
  loading: boolean;
  error: string | null;
}

function formatShortDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
    });
  } catch {
    return "";
  }
}

export function CourseIndexLedger({ curricula, loading, error }: CourseIndexLedgerProps) {
  return (
    <aside className="lg:col-span-4 min-w-0" aria-label="Course Index">
      <GlassPane delay={0.08} className="p-5 sm:p-6 h-full">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-hairline">
          <h2 className="text-[15px] font-semibold text-ink">Course Index</h2>
          <span className="font-mono text-xs px-2 py-0.5 rounded-full bg-stone text-inkMuted tabular-nums">
            {curricula.length} saved
          </span>
        </div>

        {loading ? (
          <div
            className="space-y-2.5"
            role="status"
            aria-busy="true"
            aria-label="Loading saved curricula"
          >
            <div className="h-16 rounded-[16px] bg-stone animate-pulse" />
            <div className="h-16 rounded-[16px] bg-stone animate-pulse" />
          </div>
        ) : error ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-[14px] bg-[var(--cb-down-soft)] p-3.5 text-xs font-medium text-[var(--cb-down)]"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={1.75} aria-hidden="true" />
            <span>{error}</span>
          </div>
        ) : curricula.length === 0 ? (
          <div
            role="status"
            className="rounded-[16px] border border-dashed border-controlBorder p-5 text-xs text-inkMuted leading-relaxed"
          >
            No curricula compiled yet. Index a topic or PDF on the left to generate your first
            adaptive Skill-Tree.
          </div>
        ) : (
          <ul role="list" className="space-y-2">
            {curricula.map((cur) => {
              const mastered = cur.nodes.filter((n) => n.status === "mastered").length;
              const remedial = cur.nodes.filter((n) => n.is_remedial).length;
              return (
                <li key={cur.id}>
                  <Link
                    href={`/studio/${cur.id}`}
                    className="flex items-center justify-between gap-3 rounded-[16px] bg-shellSurface px-3.5 py-3 shadow-[inset_0_0_0_1px_var(--cb-line)] hover:bg-surface hover:shadow-[inset_0_0_0_1px_var(--cb-primary)] transition-all group"
                  >
                    <div className="min-w-0">
                      <div className="text-sm font-semibold text-ink group-hover:text-signalHover transition-colors truncate">
                        {cur.title}
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-1 font-mono text-xs text-inkMuted tabular-nums">
                        <span>{cur.nodes.length} nodes</span>
                        <span>
                          {mastered}/{cur.nodes.length} mastered
                        </span>
                        {remedial > 0 && (
                          <span className="px-1.5 py-0.2 rounded-full bg-[var(--cb-warn-soft)] text-[var(--cb-warn)]">
                            {remedial} remedial
                          </span>
                        )}
                        <span>{formatShortDate(cur.created_at)}</span>
                      </div>
                    </div>
                    <span className="grid h-7 w-7 place-items-center rounded-full bg-stone text-inkMuted group-hover:bg-shell group-hover:text-[var(--cb-on-pill)] transition-colors shrink-0">
                      <ArrowUpRight className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </GlassPane>
    </aside>
  );
}

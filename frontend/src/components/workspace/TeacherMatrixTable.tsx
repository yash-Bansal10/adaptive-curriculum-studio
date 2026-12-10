"use client";

import { GlassPane } from "@/components/ui/corbel-primitives";
import type { DAGNodeDTO, MisconceptionDTO } from "@/types/api";

interface TeacherMatrixTableProps {
  nodes: DAGNodeDTO[];
  misconceptions: MisconceptionDTO[];
  selectedNodeKey: string;
  onSelectNode: (nodeKey: string) => void;
}

export function TeacherMatrixTable({
  nodes,
  misconceptions,
  selectedNodeKey,
  onSelectNode,
}: TeacherMatrixTableProps) {
  return (
    <GlassPane aria-label="Teacher Bloom Matrix" className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-[15px] font-semibold text-ink">
          Teacher Bloom&apos;s Taxonomy &amp; Mastery Matrix
        </h2>
        <span className="text-xs text-inkMuted">Select any module row to open its task.</span>
      </div>

      <div className="overflow-x-auto rounded-[16px] bg-shellSurface shadow-[inset_0_0_0_1px_var(--cb-line)]">
        <table className="w-full text-left text-xs border-collapse">
          <thead className="bg-stone/70 border-b border-hairline text-inkMuted">
            <tr>
              <th scope="col" className="py-2.5 px-3.5 font-semibold">
                Module
              </th>
              <th scope="col" className="py-2.5 px-3.5 font-semibold">
                Bloom
              </th>
              <th scope="col" className="py-2.5 px-3.5 font-semibold">
                Status
              </th>
              <th scope="col" className="py-2.5 px-3.5 font-semibold">
                Mastery
              </th>
              <th scope="col" className="py-2.5 px-3.5 font-semibold">
                Misconceptions
              </th>
              <th scope="col" className="py-2.5 px-3.5 font-semibold">
                Citation
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline text-ink">
            {nodes.map((n) => {
              const nodeIssues = misconceptions.filter(
                (m) => m.node_key === n.node_key && !m.resolved,
              );
              const isSelected = n.node_key === selectedNodeKey;
              return (
                <tr
                  key={n.node_key}
                  className={`transition-colors ${
                    isSelected ? "bg-[var(--cb-primary-soft)]/50" : "hover:bg-stone/50"
                  }`}
                >
                  <td className="py-2.5 px-3.5 font-semibold">
                    <button
                      type="button"
                      onClick={() => onSelectNode(n.node_key)}
                      aria-current={isSelected ? "true" : undefined}
                      className="w-full text-left hover:text-signalHover underline-offset-2 hover:underline rounded-sm"
                    >
                      {n.title}
                    </button>
                    {n.is_remedial && (
                      <span className="ml-1.5 font-mono text-xs text-[var(--cb-warn)]">
                        [Remedial]
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 px-3.5 font-mono">{n.bloom_level}</td>
                  <td className="py-2.5 px-3.5 capitalize">{n.status}</td>
                  <td className="py-2.5 px-3.5 font-mono tabular-nums">
                    {Math.round(n.mastery_score * 100)}%
                  </td>
                  <td className="py-2.5 px-3.5">
                    {nodeIssues.length > 0 ? (
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-[var(--cb-warn-soft)] text-[var(--cb-warn)] font-semibold">
                        {nodeIssues.length} open
                      </span>
                    ) : (
                      <span className="text-inkMuted">None</span>
                    )}
                  </td>
                  <td className="py-2.5 px-3.5 text-inkMuted">{n.source_citation || "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </GlassPane>
  );
}

import type { DAGEdgeDTO, DAGNodeDTO, NodeStatus } from "@/types/api";

export interface PositionedNode {
  node: DAGNodeDTO;
  x: number;
  y: number;
}

export interface NodeStyleMeta {
  label: string;
  borderClass: string;
  badgeClass: string;
  dotColor: string;
}

export function getNodeStatusMeta(status: NodeStatus, isRemedial: boolean): NodeStyleMeta {
  if (isRemedial || status === "remedial") {
    return {
      label: "Remedial",
      borderClass: "border-dashed border-[var(--cb-warn)] bg-surface",
      badgeClass: "bg-[var(--cb-warn-soft)] text-[var(--cb-warn)] border-[var(--cb-warn)]/40",
      dotColor: "var(--cb-warn)",
    };
  }
  switch (status) {
    case "mastered":
      return {
        label: "Mastered",
        borderClass: "border-[var(--cb-up)]/60 bg-surface",
        badgeClass: "bg-[var(--cb-up-soft)] text-[var(--cb-up)] border-[var(--cb-up)]/40",
        dotColor: "var(--cb-up)",
      };
    case "active":
      return {
        label: "Active",
        borderClass: "border-signal bg-surface",
        badgeClass: "bg-[var(--cb-primary-soft)] text-[var(--cb-primary-ink)] border-signal/40",
        dotColor: "var(--cb-primary)",
      };
    default:
      return {
        label: "Locked",
        borderClass: "border-controlBorder/70 bg-stone",
        badgeClass: "bg-stone text-inkMuted border-controlBorder/60",
        dotColor: "var(--cb-muted)",
      };
  }
}

/**
 * Deterministic topological layering for React Flow DAG visualization.
 */
export function layoutDAGNodes(nodes: DAGNodeDTO[], edges: DAGEdgeDTO[]): PositionedNode[] {
  const depth = new Map<string, number>();
  for (const n of nodes) depth.set(n.node_key, 0);

  for (let i = 0; i < nodes.length; i++) {
    for (const edge of edges) {
      const srcDepth = depth.get(edge.source_node_key) ?? 0;
      const tgtDepth = depth.get(edge.target_node_key) ?? 0;
      if (srcDepth + 1 > tgtDepth) {
        depth.set(edge.target_node_key, srcDepth + 1);
      }
    }
  }

  const columns = new Map<number, DAGNodeDTO[]>();
  for (const n of [...nodes].sort((a, b) => a.order_index - b.order_index)) {
    const col = depth.get(n.node_key) ?? 0;
    const list = columns.get(col) ?? [];
    list.push(n);
    columns.set(col, list);
  }

  const positioned: PositionedNode[] = [];
  for (const [col, colNodes] of columns.entries()) {
    colNodes.forEach((node, rowIdx) => {
      positioned.push({
        node,
        x: col * 300 + 24,
        y: rowIdx * 150 + 24,
      });
    });
  }
  return positioned;
}


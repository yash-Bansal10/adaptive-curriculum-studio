"use client";

import { useEffect, useMemo } from "react";
import {
  Background,
  Controls,
  Handle,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { CheckCircle2, Lock, PlayCircle, Sparkles } from "lucide-react";
import { getNodeStatusMeta, layoutDAGNodes } from "@/lib/dag-layout";
import type { CurriculumDAGDTO, DAGNodeDTO } from "@/types/api";

interface SkillNodeData extends Record<string, unknown> {
  dagNode: DAGNodeDTO;
  isSelected: boolean;
  onSelect: (nodeKey: string) => void;
}

function StatusIcon({ status, isRemedial }: { status: DAGNodeDTO["status"]; isRemedial: boolean }) {
  if (isRemedial || status === "remedial") {
    return (
      <Sparkles
        className="w-3.5 h-3.5 text-[var(--cb-warn)] shrink-0"
        strokeWidth={1.75}
        aria-hidden="true"
      />
    );
  }
  if (status === "mastered") {
    return (
      <CheckCircle2
        className="w-3.5 h-3.5 text-[var(--cb-up)] shrink-0"
        strokeWidth={1.75}
        aria-hidden="true"
      />
    );
  }
  if (status === "active") {
    return (
      <PlayCircle
        className="w-3.5 h-3.5 text-signal shrink-0"
        strokeWidth={1.75}
        aria-hidden="true"
      />
    );
  }
  return (
    <Lock className="w-3.5 h-3.5 text-inkMuted shrink-0" strokeWidth={1.75} aria-hidden="true" />
  );
}

function SkillTreeNode({ data }: NodeProps<Node<SkillNodeData>>) {
  const { dagNode, isSelected, onSelect } = data;
  const meta = getNodeStatusMeta(dagNode.status, dagNode.is_remedial);
  const masteryPct = Math.round(dagNode.mastery_score * 100);

  return (
    <div className="relative">
      <Handle
        type="target"
        position={Position.Left}
        className="!bg-inkMuted !w-2 !h-2"
        aria-hidden="true"
      />

      <button
        type="button"
        onClick={() => onSelect(dagNode.node_key)}
        aria-pressed={isSelected}
        aria-label={`${dagNode.title}, ${meta.label}, ${masteryPct}% mastery, ${dagNode.bloom_level} level`}
        className={`w-64 rounded-[18px] border px-4 py-3 text-left shadow-[var(--cb-shadow-lift)] transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-signal ${meta.borderClass} ${
          isSelected
            ? "ring-2 ring-signal ring-offset-2 ring-offset-canvas"
            : "hover:border-ink/60"
        }`}
      >
        <div className="flex items-center justify-between gap-2 mb-2">
          <span
            className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border text-xs font-semibold ${meta.badgeClass}`}
          >
            <StatusIcon status={dagNode.status} isRemedial={dagNode.is_remedial} />
            {meta.label}
          </span>
          <span className="text-xs font-mono font-semibold text-inkMuted tabular-nums">
            {masteryPct}%
          </span>
        </div>

        <div className="text-sm font-semibold text-ink leading-snug line-clamp-2">
          {dagNode.title}
        </div>

        <div className="mt-2.5 flex items-center justify-between gap-2 text-xs text-inkMuted">
          <span className="px-2 py-0.5 rounded-full bg-stone text-ink font-mono text-xs">
            {dagNode.bloom_level}
          </span>
          {dagNode.source_citation && (
            <span className="truncate max-w-[120px]">{dagNode.source_citation}</span>
          )}
        </div>
      </button>

      <Handle
        type="source"
        position={Position.Right}
        className="!bg-signal !w-2 !h-2"
        aria-hidden="true"
      />
    </div>
  );
}

const nodeTypes = { skillNode: SkillTreeNode };

function FlowCanvas({
  nodes,
  edges,
  nodeCount,
  onSelectNode,
}: {
  nodes: Node<SkillNodeData>[];
  edges: Edge[];
  nodeCount: number;
  onSelectNode: (nodeKey: string) => void;
}) {
  const { fitView } = useReactFlow();

  useEffect(() => {
    const id = window.requestAnimationFrame(() => {
      void fitView({ padding: 0.25, duration: 250 });
    });
    return () => window.cancelAnimationFrame(id);
  }, [fitView, nodeCount]);

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      onNodeClick={(_event, node) => onSelectNode(node.id)}
      fitView
      fitViewOptions={{ padding: 0.25 }}
      proOptions={{ hideAttribution: true }}
    >
      <Background color="var(--cb-line-2)" gap={20} size={1} />
      <Controls />
    </ReactFlow>
  );
}

interface SkillTreeGraphProps {
  dag: CurriculumDAGDTO;
  selectedNodeKey: string;
  onSelectNode: (nodeKey: string) => void;
}

export function SkillTreeGraph({ dag, selectedNodeKey, onSelectNode }: SkillTreeGraphProps) {
  const { rfNodes, rfEdges } = useMemo(() => {
    const positioned = layoutDAGNodes(dag.nodes, dag.edges);
    const remedialKeys = new Set(dag.nodes.filter((n) => n.is_remedial).map((n) => n.node_key));

    const nodes: Node<SkillNodeData>[] = positioned.map(({ node, x, y }) => ({
      id: node.node_key,
      type: "skillNode",
      position: { x, y },
      data: {
        dagNode: node,
        isSelected: node.node_key === selectedNodeKey,
        onSelect: onSelectNode,
      },
    }));

    const edges: Edge[] = dag.edges.map((e) => {
      const isRemedialEdge = remedialKeys.has(e.target_node_key);
      return {
        id: `${e.source_node_key}->${e.target_node_key}`,
        source: e.source_node_key,
        target: e.target_node_key,
        type: "smoothstep",
        animated: isRemedialEdge,
        style: {
          stroke: isRemedialEdge ? "var(--cb-warn)" : "var(--cb-muted)",
          strokeWidth: isRemedialEdge ? 2 : 1.5,
          strokeDasharray: isRemedialEdge ? "5 4" : undefined,
        },
      };
    });

    return { rfNodes: nodes, rfEdges: edges };
  }, [dag, selectedNodeKey, onSelectNode]);

  return (
    <div className="h-72 sm:h-80 lg:h-96 w-full rounded-[18px] bg-stone/60 shadow-[inset_0_0_0_1px_var(--cb-line)] overflow-hidden">
      <ReactFlowProvider>
        <FlowCanvas
          nodes={rfNodes}
          edges={rfEdges}
          nodeCount={dag.nodes.length}
          onSelectNode={onSelectNode}
        />
      </ReactFlowProvider>
    </div>
  );
}

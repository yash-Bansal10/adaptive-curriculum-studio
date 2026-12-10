"use client";

import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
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
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Cpu,
  FileCode2,
  ShieldCheck,
  X,
} from "lucide-react";
import { CORBEL_EXPO, GlassPane, RiseTitle } from "@/components/ui/corbel-primitives";
import {
  BACKEND_FLOW_EDGES,
  BACKEND_FLOW_NODES,
  type BackendFlowNodeSpec,
} from "@/lib/backend-architecture";

interface BackendNodeData extends Record<string, unknown> {
  spec: BackendFlowNodeSpec;
  isSelected: boolean;
  onSelect: (id: string) => void;
}

function getLayerBadgeStyle(layer: BackendFlowNodeSpec["layer"]): string {
  switch (layer) {
    case "Client":
      return "bg-stone text-ink";
    case "Controller & Auth":
      return "bg-[var(--cb-sea-soft)] text-[var(--cb-sea)]";
    case "Service Layer":
      return "bg-[var(--cb-primary-soft)] text-[var(--cb-primary-ink)]";
    case "RAG & SQLite":
      return "bg-[var(--cb-warn-soft)] text-[var(--cb-warn)]";
    case "LangGraph Agent":
      return "bg-[var(--cb-down-soft)] text-[var(--cb-down)]";
    case "Provider & Sandbox":
      return "bg-[var(--cb-primary-soft)] text-[var(--cb-primary-ink)]";
    case "Streaming Output":
      return "bg-[var(--cb-up-soft)] text-[var(--cb-up)]";
  }
}

function BackendFlowNode({ data }: NodeProps<Node<BackendNodeData>>) {
  const { spec, isSelected, onSelect } = data;
  const badgeClass = getLayerBadgeStyle(spec.layer);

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
        onClick={() => onSelect(spec.id)}
        aria-pressed={isSelected}
        aria-label={`Step ${spec.stepNumber}: ${spec.title} (${spec.layer})`}
        className={`w-60 rounded-[18px] border bg-surface px-3.5 py-3 text-left shadow-[var(--cb-shadow-lift)] transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-signal ${
          isSelected
            ? "border-signal ring-2 ring-signal ring-offset-2 ring-offset-canvas"
            : "border-controlBorder/70 hover:border-ink"
        }`}
      >
        <div className="flex items-center justify-between gap-2 mb-2">
          <span
            className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold ${badgeClass}`}
          >
            {spec.layer}
          </span>
          <span className="font-mono text-xs text-inkMuted tabular-nums">
            #{spec.stepNumber}
          </span>
        </div>

        <div className="text-sm font-semibold text-ink leading-snug">{spec.title}</div>
        <div className="text-xs text-inkMuted mt-1">{spec.shortRole}</div>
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

const nodeTypes = { backendNode: BackendFlowNode };

function BackendFlowCanvas({
  nodes,
  edges,
  panelOpen,
  onSelect,
}: {
  nodes: Node<BackendNodeData>[];
  edges: Edge[];
  panelOpen: boolean;
  onSelect: (id: string) => void;
}) {
  const { fitView } = useReactFlow();

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void fitView({ padding: 0.2, duration: 220 });
    }, 60);
    return () => window.clearTimeout(timer);
  }, [fitView, panelOpen]);

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      onNodeClick={(_e, node) => onSelect(node.id)}
      fitView
      fitViewOptions={{ padding: 0.2 }}
      proOptions={{ hideAttribution: true }}
    >
      <Background color="var(--cb-line-2)" gap={20} size={1} />
      <Controls />
    </ReactFlow>
  );
}

export function BackendFlowExplorer() {
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const selectedSpec =
    BACKEND_FLOW_NODES.find((n) => n.id === selectedId) ?? null;

  const { rfNodes, rfEdges } = useMemo(() => {
    const nodes: Node<BackendNodeData>[] = BACKEND_FLOW_NODES.map((spec) => ({
      id: spec.id,
      type: "backendNode",
      position: { x: spec.x, y: spec.y },
      data: {
        spec,
        isSelected: spec.id === selectedId,
        onSelect: setSelectedId,
      },
    }));

    const edges: Edge[] = BACKEND_FLOW_EDGES.map((e) => {
      const stroke =
        e.highlight === "critic"
          ? "var(--cb-down)"
          : e.highlight === "remedial"
            ? "var(--cb-warn)"
            : "var(--cb-muted)";
      return {
        id: e.id,
        source: e.source,
        target: e.target,
        label: e.label,
        type: "smoothstep",
        animated: Boolean(e.dashed),
        labelStyle: { fontSize: 11, fill: "var(--cb-text)", fontFamily: "ui-monospace, monospace" },
        labelBgStyle: { fill: "var(--cb-surface)", fillOpacity: 0.94 },
        style: {
          stroke,
          strokeWidth: e.highlight ? 2 : 1.5,
          strokeDasharray: e.dashed ? "5 4" : undefined,
        },
      };
    });

    return { rfNodes: nodes, rfEdges: edges };
  }, [selectedId]);

  const currentIdx = selectedSpec
    ? BACKEND_FLOW_NODES.findIndex((n) => n.id === selectedSpec.id)
    : -1;

  return (
    <section
      aria-label="Backend Request Flow Architecture"
      className="flex-1 grid grid-cols-1 xl:grid-cols-12 gap-4 items-stretch"
    >
      <GlassPane
        className={`${
          selectedSpec ? "xl:col-span-7" : "xl:col-span-12"
        } min-w-0 p-5 flex flex-col gap-4`}
      >
        <div className="flex flex-wrap items-baseline justify-between gap-3 pb-3 border-b border-hairline">
          <div>
            <RiseTitle
              text="Backend Request Flow & Multi-Agent Architecture"
              className="text-lg sm:text-xl"
            />
            <p className="text-xs text-inkMuted mt-0.5">
              Click any component node to inspect that exact step, code files, and security
              guardrails on the right.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-xs text-inkMuted font-mono">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-3 h-0.5 bg-inkMuted inline-block" aria-hidden="true" />
              Request Flow
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span
                className="w-3 h-0.5 border-t-2 border-dashed border-[var(--cb-down)] inline-block"
                aria-hidden="true"
              />
              Critic Loop
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span
                className="w-3 h-0.5 border-t-2 border-dashed border-[var(--cb-warn)] inline-block"
                aria-hidden="true"
              />
              Remedial Write
            </span>
          </div>
        </div>

        <div className="h-[440px] lg:h-[520px] w-full rounded-[18px] bg-stone/60 shadow-[inset_0_0_0_1px_var(--cb-line)] overflow-hidden">
          <ReactFlowProvider>
            <BackendFlowCanvas
              nodes={rfNodes}
              edges={rfEdges}
              panelOpen={Boolean(selectedSpec)}
              onSelect={setSelectedId}
            />
          </ReactFlowProvider>
        </div>

        <div className="flex flex-wrap gap-1.5" aria-label="Quick step selector">
          {BACKEND_FLOW_NODES.map((n) => (
            <button
              key={n.id}
              type="button"
              onClick={() => setSelectedId(n.id)}
              aria-pressed={n.id === selectedId}
              className={`px-3 py-1.5 rounded-full text-xs font-mono font-semibold transition-all ${
                n.id === selectedId
                  ? "bg-shell text-[var(--cb-on-pill)] shadow-[var(--cb-shadow-lift)]"
                  : "bg-shellSurface text-ink shadow-[inset_0_0_0_1px_var(--cb-line)] hover:bg-surface"
              }`}
            >
              {n.stepNumber}. {n.title.split(" (")[0]}
            </button>
          ))}
        </div>
      </GlassPane>

      <AnimatePresence mode="wait">
        {selectedSpec && (
          <motion.aside
            key={selectedSpec.id}
            aria-label="Selected Backend Step Details"
            initial={{ opacity: 0, x: 16 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: 12, transition: { duration: 0.16 } }}
            transition={{ duration: 0.35, ease: CORBEL_EXPO }}
            className="xl:col-span-5 min-w-0 cb-float p-5 flex flex-col gap-4"
          >
            <div className="flex items-start justify-between gap-3 pb-3 border-b border-hairline">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2 mb-1.5">
                  <span className="font-mono text-xs px-2.5 py-0.5 rounded-full bg-shell text-[var(--cb-on-pill)] font-semibold">
                    Step {selectedSpec.stepNumber} / {BACKEND_FLOW_NODES.length}
                  </span>
                  <span
                    className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${getLayerBadgeStyle(selectedSpec.layer)}`}
                  >
                    {selectedSpec.layer}
                  </span>
                </div>
                <h2 className="text-base font-semibold text-ink break-words">
                  {selectedSpec.title}
                </h2>
              </div>

              <button
                type="button"
                onClick={() => setSelectedId(null)}
                aria-label="Close step inspector panel"
                className="cb-btn h-8 w-8 px-0 justify-center shrink-0"
              >
                <X className="w-4 h-4" strokeWidth={1.75} aria-hidden="true" />
              </button>
            </div>

            <div className="space-y-1.5">
              <h3 className="flex items-center gap-1.5 font-mono text-xs uppercase tracking-wider text-inkMuted">
                <Cpu className="w-3.5 h-3.5 text-signal" strokeWidth={1.75} aria-hidden="true" />
                What Happens in This Step
              </h3>
              <p className="text-sm text-ink leading-relaxed break-words">{selectedSpec.summary}</p>
            </div>

            <div className="rounded-[16px] bg-stone/70 p-3.5 space-y-1 shadow-[inset_0_0_0_1px_var(--cb-line)]">
              <div className="font-mono text-xs uppercase tracking-wider text-inkMuted">
                Data Handoff
              </div>
              <p className="font-mono text-xs text-ink break-words">{selectedSpec.inputOutput}</p>
            </div>

            <div className="space-y-2">
              <h3 className="flex items-center gap-1.5 font-mono text-xs uppercase tracking-wider text-inkMuted">
                <FileCode2
                  className="w-3.5 h-3.5 text-signal"
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                Verified Code Files &amp; Symbols
              </h3>
              <div className="rounded-[16px] bg-shellSurface p-3.5 space-y-2.5 shadow-[inset_0_0_0_1px_var(--cb-line)]">
                <ul className="space-y-1 font-mono text-xs text-ink">
                  {selectedSpec.files.map((file) => (
                    <li key={file} className="break-all">
                      {file}
                    </li>
                  ))}
                </ul>
                <div className="flex flex-wrap gap-1.5 pt-2 border-t border-hairline">
                  {selectedSpec.symbols.map((sym) => (
                    <span
                      key={sym}
                      className="font-mono text-xs px-2.5 py-0.5 rounded-full bg-stone text-ink"
                    >
                      {sym}
                    </span>
                  ))}
                </div>
              </div>
            </div>

            <div className="space-y-2">
              <h3 className="flex items-center gap-1.5 font-mono text-xs uppercase tracking-wider text-inkMuted">
                <ShieldCheck
                  className="w-3.5 h-3.5 text-[var(--cb-up)]"
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                Architecture &amp; Security Guarantees
              </h3>
              <ul className="space-y-2 rounded-[16px] bg-shellSurface p-3.5 text-xs text-ink shadow-[inset_0_0_0_1px_var(--cb-line)]">
                {selectedSpec.guardrails.map((rule) => (
                  <li key={rule} className="flex items-start gap-2">
                    <CheckCircle2
                      className="w-3.5 h-3.5 text-[var(--cb-up)] shrink-0 mt-0.5"
                      strokeWidth={1.75}
                      aria-hidden="true"
                    />
                    <span className="leading-relaxed break-words">{rule}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-auto pt-3 border-t border-hairline flex items-center justify-between gap-2">
              <button
                type="button"
                disabled={currentIdx <= 0}
                onClick={() => {
                  if (currentIdx > 0) setSelectedId(BACKEND_FLOW_NODES[currentIdx - 1].id);
                }}
                className="cb-btn h-9 px-3.5 text-xs"
              >
                <ArrowLeft className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
                Previous Step
              </button>
              <button
                type="button"
                disabled={currentIdx < 0 || currentIdx >= BACKEND_FLOW_NODES.length - 1}
                onClick={() => {
                  if (currentIdx >= 0 && currentIdx < BACKEND_FLOW_NODES.length - 1) {
                    setSelectedId(BACKEND_FLOW_NODES[currentIdx + 1].id);
                  }
                }}
                className="cb-btn cb-btn-ink h-9 px-3.5 text-xs"
              >
                Next Step
                <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
              </button>
            </div>
          </motion.aside>
        )}
      </AnimatePresence>
    </section>
  );
}

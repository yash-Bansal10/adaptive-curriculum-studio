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
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Code2,
  Cpu,
  FileCode2,
  Layers,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sigma,
  Sparkles,
  X,
} from "lucide-react";
import {
  CORBEL_EXPO,
  CountUp,
  GlassPane,
  KpiTile,
  RiseTitle,
  Segmented,
} from "@/components/ui/corbel-primitives";
import { LatexFormula } from "@/components/ui/latex-formula";
import {
  AGENTIC_EVAL_LAYERS,
  AGENTIC_FLOW_EDGES,
  AGENTIC_FLOW_NODES,
  AGENT_PROMPT_SPECS,
  MODEL_BENCHMARK_GAPS,
  type AgenticStageSpec,
} from "@/lib/agentic-flow-data";
import { ApiRequestError, apiRequest } from "@/lib/api-client";
import type { ChunkHitDTO, SessionMetricsDTO, SyllabusDTO } from "@/types/api";

interface AgenticNodeData extends Record<string, unknown> {
  spec: AgenticStageSpec;
  isSelected: boolean;
  onSelect: (id: string) => void;
}

function getPhaseBadgeStyle(phase: AgenticStageSpec["phase"]): string {
  switch (phase) {
    case "Ingestion":
    case "Chunking":
      return "bg-[var(--cb-sea-soft)] text-[var(--cb-sea)]";
    case "Indexing":
    case "Query":
      return "bg-[var(--cb-primary-soft)] text-[var(--cb-primary-ink)]";
    case "Reranking":
    case "Retrieval":
      return "bg-[var(--cb-warn-soft)] text-[var(--cb-warn)]";
    case "Prompting":
      return "bg-[var(--cb-down-soft)] text-[var(--cb-down)]";
    case "LLM & Agents":
      return "bg-[var(--cb-up-soft)] text-[var(--cb-up)]";
  }
}

function AgenticStageNode({ data }: NodeProps<Node<AgenticNodeData>>) {
  const { spec, isSelected, onSelect } = data;
  const badgeClass = getPhaseBadgeStyle(spec.phase);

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
        aria-label={`${spec.title} (${spec.phase})`}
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
            {spec.phase}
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

const nodeTypes = { agenticStage: AgenticStageNode };

function AgenticFlowCanvas({
  nodes,
  edges,
  panelOpen,
  onSelect,
}: {
  nodes: Node<AgenticNodeData>[];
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

interface AgenticFlowExplorerProps {
  syllabusId?: string | null;
  defaultQuery?: string;
  metrics?: SessionMetricsDTO | null;
}

type AgenticSubTab = "pipeline" | "formulas" | "prompts" | "probe" | "evals";
type RetrievalStrategy = "contextual_bm25" | "raw_bm25" | "hybrid";

const STRATEGY_LABELS: Record<RetrievalStrategy, string> = {
  contextual_bm25: "Contextual Chunking (BM25)",
  raw_bm25: "Raw BM25 (No Context Header)",
  hybrid: "Hybrid (Contextual + Hash Vector)",
};

function splitContextualChunk(text: string): { header: string | null; body: string } {
  const match = /^\[(Course:[^\]]+)\]\s*(.*)$/.exec(text);
  if (!match) {
    return { header: null, body: text };
  }
  return { header: match[1], body: match[2] };
}

export function AgenticFlowExplorer({
  syllabusId = null,
  defaultQuery = "",
  metrics = null,
}: AgenticFlowExplorerProps) {
  const [activeSubTab, setActiveSubTab] = useState<AgenticSubTab>("pipeline");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedPromptAgent, setSelectedPromptAgent] = useState<string>(
    AGENT_PROMPT_SPECS[1].agentName,
  );

  const [queryText, setQueryText] = useState(defaultQuery || "core concepts");
  const [topK, setTopK] = useState<4 | 6>(4);
  const [strategy, setStrategy] = useState<RetrievalStrategy>("contextual_bm25");
  const [probeMode, setProbeMode] = useState<"search" | "browse">("search");
  const [hits, setHits] = useState<ChunkHitDTO[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [chunkSize, setChunkSize] = useState(600);
  const [overlap, setOverlap] = useState(100);
  const [rechunking, setRechunking] = useState(false);
  const [rechunkMessage, setRechunkMessage] = useState<string | null>(null);
  const [rechunkError, setRechunkError] = useState<string | null>(null);

  useEffect(() => {
    if (defaultQuery.trim()) {
      setQueryText(defaultQuery);
    }
  }, [defaultQuery]);

  const selectedSpec = AGENTIC_FLOW_NODES.find((n) => n.id === selectedId) ?? null;
  const currentIdx = selectedSpec
    ? AGENTIC_FLOW_NODES.findIndex((n) => n.id === selectedSpec.id)
    : -1;

  const activePromptSpec =
    AGENT_PROMPT_SPECS.find((p) => p.agentName === selectedPromptAgent) ?? AGENT_PROMPT_SPECS[0];
  const formulaStages = AGENTIC_FLOW_NODES.filter((n) => n.formulas && n.formulas.length > 0);

  const { rfNodes, rfEdges } = useMemo(() => {
    const nodes: Node<AgenticNodeData>[] = AGENTIC_FLOW_NODES.map((spec) => ({
      id: spec.id,
      type: "agenticStage",
      position: { x: spec.x, y: spec.y },
      data: {
        spec,
        isSelected: spec.id === selectedId,
        onSelect: setSelectedId,
      },
    }));

    const edges: Edge[] = AGENTIC_FLOW_EDGES.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.label,
      type: "smoothstep",
      animated: Boolean(e.dashed),
      labelStyle: { fontSize: 11, fill: "var(--cb-text)", fontFamily: "ui-monospace, monospace" },
      labelBgStyle: { fill: "var(--cb-surface)", fillOpacity: 0.94 },
      style: {
        stroke: e.dashed ? "var(--cb-down)" : "var(--cb-muted)",
        strokeWidth: e.dashed ? 2 : 1.5,
        strokeDasharray: e.dashed ? "5 4" : undefined,
      },
    }));

    return { rfNodes: nodes, rfEdges: edges };
  }, [selectedId]);

  async function fetchLiveChunks(
    trimmedQuery: string,
    selectedStrategy: RetrievalStrategy = strategy,
  ) {
    if (!syllabusId || !trimmedQuery) return;
    setSearchError(null);
    setSearching(true);
    setProbeMode("search");
    try {
      const res = await apiRequest<ChunkHitDTO[]>(
        `/api/syllabus/${encodeURIComponent(syllabusId)}/chunks?q=${encodeURIComponent(trimmedQuery)}&top_k=${topK}&strategy=${encodeURIComponent(selectedStrategy)}`,
      );
      setHits(res);
    } catch (err) {
      setSearchError(
        err instanceof ApiRequestError ? err.message : "Failed to run live RAG chunk query.",
      );
    } finally {
      setSearching(false);
    }
  }

  async function handleInspectAllChunks() {
    if (!syllabusId) return;
    setSearchError(null);
    setSearching(true);
    setProbeMode("browse");
    try {
      const res = await apiRequest<ChunkHitDTO[]>(
        `/api/syllabus/${encodeURIComponent(syllabusId)}/chunks/all?limit=50`,
      );
      setHits(res);
    } catch (err) {
      setSearchError(
        err instanceof ApiRequestError ? err.message : "Failed to load indexed contextual chunks.",
      );
    } finally {
      setSearching(false);
    }
  }

  async function handleRunLiveRetrieval(e: React.FormEvent) {
    e.preventDefault();
    await fetchLiveChunks(queryText.trim(), strategy);
  }

  async function handleRechunk() {
    if (!syllabusId || rechunking) return;
    setRechunkError(null);
    setRechunkMessage(null);
    if (chunkSize <= overlap) {
      setRechunkError("Chunk size must be strictly greater than overlap.");
      return;
    }
    setRechunking(true);
    try {
      const res = await apiRequest<SyllabusDTO>(
        `/api/syllabus/${encodeURIComponent(syllabusId)}/rechunk`,
        {
          method: "POST",
          body: JSON.stringify({ chunk_size: chunkSize, overlap }),
        },
      );
      setRechunkMessage(
        `Re-chunked "${res.title}" into ${res.chunk_count} contextual chunk${res.chunk_count === 1 ? "" : "s"} (${chunkSize}/${overlap} chars).`,
      );
      if (probeMode === "browse") {
        await handleInspectAllChunks();
      } else if (hits !== null && queryText.trim()) {
        await fetchLiveChunks(queryText.trim(), strategy);
      }
    } catch (err) {
      setRechunkError(
        err instanceof ApiRequestError ? err.message : "Failed to re-chunk syllabus.",
      );
    } finally {
      setRechunking(false);
    }
  }

  const wrappedContextPreview = hits
    ? `<untrusted_context name="syllabus_chunks">\n${hits
        .map((h) => `[${h.page_or_section}] ${h.text}`)
        .join("\n")
        .replace(/<\/untrusted_context>/g, "[/untrusted_context]")}\n</untrusted_context>`
    : "";

  return (
    <div className="flex-1 flex flex-col gap-4">
      <GlassPane className="p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <RiseTitle text="Agentic Flow & RAG Pipeline" className="text-lg sm:text-xl" />
          <p className="text-xs text-inkMuted mt-0.5">
            Switch views below to inspect the pipeline graph, LaTeX math, agent prompts, or live
            BM25 retrieval.
          </p>
        </div>

        <div className="overflow-x-auto max-w-full">
          <Segmented
            tabs
            small
            label="Agentic flow sections"
            items={[
              { id: "pipeline", label: "Pipeline Graph" },
              { id: "formulas", label: "Math Formulas" },
              { id: "prompts", label: "System Prompts" },
              { id: "probe", label: "Live RAG Probe" },
              { id: "evals", label: "Evals" },
            ]}
            value={activeSubTab}
            onChange={(tab) => setActiveSubTab(tab)}
          />
        </div>
      </GlassPane>

      <AnimatePresence mode="wait" initial={false}>
        {activeSubTab === "pipeline" && (
          <motion.section
            key="pipeline"
            role="tabpanel"
            aria-label="Agentic RAG and Prompt Pipeline"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6, transition: { duration: 0.14 } }}
            transition={{ duration: 0.28, ease: CORBEL_EXPO }}
            className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-stretch"
          >
            <GlassPane
              className={`${
                selectedSpec ? "xl:col-span-7" : "xl:col-span-12"
              } min-w-0 p-5 flex flex-col gap-4`}
            >
              <div className="flex flex-wrap items-baseline justify-between gap-3 pb-3 border-b border-hairline">
                <p className="text-xs text-inkMuted">
                  Click any node to inspect PDF ingestion &rarr; chunking &rarr; indexing &rarr;
                  query &rarr; BM25 reranking &rarr; retrieval &rarr; system prompt &rarr; LLM.
                </p>
                <div className="flex flex-wrap items-center gap-3 text-xs text-inkMuted font-mono">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-3 h-0.5 bg-inkMuted inline-block" aria-hidden="true" />
                    Forward Pipeline
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span
                      className="w-3 h-0.5 border-t-2 border-dashed border-[var(--cb-down)] inline-block"
                      aria-hidden="true"
                    />
                    Critic / Schema Retry
                  </span>
                </div>
              </div>

              <div className="h-[380px] lg:h-[440px] w-full rounded-[18px] bg-stone/60 shadow-[inset_0_0_0_1px_var(--cb-line)] overflow-hidden">
                <ReactFlowProvider>
                  <AgenticFlowCanvas
                    nodes={rfNodes}
                    edges={rfEdges}
                    panelOpen={Boolean(selectedSpec)}
                    onSelect={setSelectedId}
                  />
                </ReactFlowProvider>
              </div>

              <div className="flex flex-wrap gap-1.5" aria-label="Quick pipeline stage selector">
                {AGENTIC_FLOW_NODES.map((n) => (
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
                    {n.title}
                  </button>
                ))}
              </div>
            </GlassPane>

        <AnimatePresence mode="wait">
          {selectedSpec && (
            <motion.aside
              key={selectedSpec.id}
              aria-label="Selected Agentic Stage Details"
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
                      Stage {selectedSpec.stepNumber} / {AGENTIC_FLOW_NODES.length}
                    </span>
                    <span
                      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${getPhaseBadgeStyle(selectedSpec.phase)}`}
                    >
                      {selectedSpec.phase}
                    </span>
                  </div>
                  <h2 className="text-base font-semibold text-ink break-words">
                    {selectedSpec.title}
                  </h2>
                </div>

                <button
                  type="button"
                  onClick={() => setSelectedId(null)}
                  aria-label="Close stage inspector panel"
                  className="cb-btn h-8 w-8 px-0 justify-center shrink-0"
                >
                  <X className="w-4 h-4" strokeWidth={1.75} aria-hidden="true" />
                </button>
              </div>

              <div className="space-y-1.5">
                <h3 className="flex items-center gap-1.5 font-mono text-xs uppercase tracking-wider text-inkMuted">
                  <Cpu className="w-3.5 h-3.5 text-signal" strokeWidth={1.75} aria-hidden="true" />
                  Stage Mechanics
                </h3>
                <p className="text-sm text-ink leading-relaxed break-words">
                  {selectedSpec.summary}
                </p>
              </div>

              <div className="flex flex-wrap gap-1.5">
                {selectedSpec.parameters.map((param) => (
                  <span
                    key={param}
                    className="font-mono text-xs px-2.5 py-1 rounded-full bg-stone text-ink"
                  >
                    {param}
                  </span>
                ))}
              </div>

              <div className="rounded-[16px] bg-stone/70 p-3.5 space-y-1 shadow-[inset_0_0_0_1px_var(--cb-line)]">
                <div className="font-mono text-xs uppercase tracking-wider text-inkMuted">
                  Transformation
                </div>
                <p className="font-mono text-xs text-ink break-words">{selectedSpec.inputOutput}</p>
              </div>

              {selectedSpec.formulas && selectedSpec.formulas.length > 0 && (
                <div className="space-y-2">
                  <h3 className="flex items-center gap-1.5 font-mono text-xs uppercase tracking-wider text-inkMuted">
                    <Sigma className="w-3.5 h-3.5 text-signal" strokeWidth={1.75} aria-hidden="true" />
                    Mathematical Formulas
                  </h3>
                  <div className="space-y-2">
                    {selectedSpec.formulas.map((f) => (
                      <div
                        key={f.name}
                        className="rounded-[16px] bg-shellSurface p-3.5 space-y-1.5 shadow-[inset_0_0_0_1px_var(--cb-line)]"
                      >
                        <div className="text-xs font-semibold text-ink">{f.name}</div>
                        <LatexFormula expression={f.expression} />
                        <p className="text-xs text-inkMuted leading-relaxed">{f.explanation}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="space-y-1.5">
                <h3 className="flex items-center gap-1.5 font-mono text-xs uppercase tracking-wider text-inkMuted">
                  <Code2 className="w-3.5 h-3.5 text-signal" strokeWidth={1.75} aria-hidden="true" />
                  Exact Implementation Snippet
                </h3>
                <pre className="rounded-[16px] bg-[#1E293B] text-[#F3F4F6] p-3.5 text-xs font-mono overflow-x-auto leading-relaxed">
                  <code>{selectedSpec.codePreview}</code>
                </pre>
              </div>

              <div className="space-y-2">
                <h3 className="flex items-center gap-1.5 font-mono text-xs uppercase tracking-wider text-inkMuted">
                  <FileCode2
                    className="w-3.5 h-3.5 text-signal"
                    strokeWidth={1.75}
                    aria-hidden="true"
                  />
                  Verified Files &amp; Symbols
                </h3>
                <div className="rounded-[16px] bg-shellSurface p-3.5 space-y-2 shadow-[inset_0_0_0_1px_var(--cb-line)]">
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

              <div className="mt-auto pt-3 border-t border-hairline flex items-center justify-between gap-2">
                <button
                  type="button"
                  disabled={currentIdx <= 0}
                  onClick={() => {
                    if (currentIdx > 0) setSelectedId(AGENTIC_FLOW_NODES[currentIdx - 1].id);
                  }}
                  className="cb-btn h-9 px-3.5 text-xs"
                >
                  <ArrowLeft className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
                  Previous Stage
                </button>
                <button
                  type="button"
                  disabled={currentIdx < 0 || currentIdx >= AGENTIC_FLOW_NODES.length - 1}
                  onClick={() => {
                    if (currentIdx >= 0 && currentIdx < AGENTIC_FLOW_NODES.length - 1) {
                      setSelectedId(AGENTIC_FLOW_NODES[currentIdx + 1].id);
                    }
                  }}
                  className="cb-btn cb-btn-ink h-9 px-3.5 text-xs"
                >
                  Next Stage
                  <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
                </button>
              </div>
            </motion.aside>
          )}
        </AnimatePresence>
      </motion.section>
        )}

        {activeSubTab === "formulas" && (
          <motion.div
            key="formulas"
            role="tabpanel"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6, transition: { duration: 0.14 } }}
            transition={{ duration: 0.28, ease: CORBEL_EXPO }}
          >
            <GlassPane className="p-5 flex flex-col gap-4" aria-label="Mathematical Formulas Reference">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-hairline">
                <div className="flex items-center gap-2">
                  <Sigma className="w-4 h-4 text-signal" strokeWidth={1.75} aria-hidden="true" />
                  <h2 className="text-[15px] font-semibold text-ink">
                    Mathematical Formulas: Chunking, Feature Hashing &amp; BM25 Reranking
                  </h2>
                </div>
                <span className="font-mono text-xs text-inkMuted">
                  pdf_parser.py &middot; vector_store.py
                </span>
              </div>

              <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
                {formulaStages.map((stage) => (
                  <div
                    key={stage.id}
                    className="min-w-0 rounded-[18px] bg-shellSurface p-4 space-y-3 shadow-[inset_0_0_0_1px_var(--cb-line)]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-ink">{stage.title}</span>
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedId(stage.id);
                          setActiveSubTab("pipeline");
                        }}
                        className="text-xs font-mono font-semibold text-signalHover hover:underline"
                      >
                        Inspect Stage &rarr;
                      </button>
                    </div>
                    <div className="space-y-2.5">
                      {stage.formulas?.map((f) => (
                        <div key={f.name} className="space-y-1">
                          <div className="text-xs font-semibold text-inkMuted">{f.name}</div>
                          <LatexFormula expression={f.expression} />
                          <p className="text-xs text-inkMuted leading-relaxed">{f.explanation}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </GlassPane>
          </motion.div>
        )}

        {activeSubTab === "prompts" && (
          <motion.div
            key="prompts"
            role="tabpanel"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6, transition: { duration: 0.14 } }}
            transition={{ duration: 0.28, ease: CORBEL_EXPO }}
          >
            <GlassPane className="p-5 flex flex-col gap-4" aria-label="System Prompts and Schemas">
          <div className="flex items-center justify-between gap-2 pb-3 border-b border-hairline">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-signal" strokeWidth={1.75} aria-hidden="true" />
              <h2 className="text-[15px] font-semibold text-ink">
                Exact Agent System Prompts &amp; Output Schemas
              </h2>
            </div>
            <span className="font-mono text-xs text-inkMuted">prompts.py</span>
          </div>

          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Select agent role">
            {AGENT_PROMPT_SPECS.map((spec) => (
              <button
                key={spec.agentName}
                type="button"
                aria-pressed={spec.agentName === selectedPromptAgent}
                onClick={() => setSelectedPromptAgent(spec.agentName)}
                className={`px-3 py-1.5 rounded-full text-xs font-mono font-semibold transition-all ${
                  spec.agentName === selectedPromptAgent
                    ? "bg-shell text-[var(--cb-on-pill)] shadow-[var(--cb-shadow-lift)]"
                    : "bg-shellSurface text-ink shadow-[inset_0_0_0_1px_var(--cb-line)] hover:bg-surface"
                }`}
              >
                {spec.agentName}
              </button>
            ))}
          </div>

          <div className="space-y-3">
            <p className="text-xs text-inkMuted leading-relaxed">{activePromptSpec.purpose}</p>

            <div className="space-y-1">
              <div className="font-mono text-xs uppercase tracking-wider text-inkMuted">
                System Prompt Sent to LLM
              </div>
              <pre className="rounded-[16px] bg-[#1E293B] text-[#F3F4F6] p-3.5 text-xs font-mono whitespace-pre-wrap leading-relaxed">
                {activePromptSpec.systemPrompt}
              </pre>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="rounded-[16px] bg-shellSurface p-3.5 space-y-1 shadow-[inset_0_0_0_1px_var(--cb-line)]">
                <div className="font-mono text-xs uppercase tracking-wider text-inkMuted">
                  User Prompt + Untrusted Delimiters
                </div>
                <p className="font-mono text-xs text-ink break-words">
                  {activePromptSpec.userContextShape}
                </p>
              </div>
              <div className="rounded-[16px] bg-shellSurface p-3.5 space-y-1 shadow-[inset_0_0_0_1px_var(--cb-line)]">
                <div className="font-mono text-xs uppercase tracking-wider text-inkMuted">
                  Enforced Pydantic Schema
                </div>
                <p className="font-mono text-xs text-ink break-words">
                  {activePromptSpec.outputSchema}
                </p>
              </div>
            </div>
          </div>
            </GlassPane>
          </motion.div>
        )}

        {activeSubTab === "probe" && (
          <motion.div
            key="probe"
            role="tabpanel"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6, transition: { duration: 0.14 } }}
            transition={{ duration: 0.28, ease: CORBEL_EXPO }}
          >
            <GlassPane className="p-5 flex flex-col gap-4" aria-label="Live RAG Retrieval Probe">
          <div className="flex items-center justify-between gap-2 pb-3 border-b border-hairline">
            <div className="flex items-center gap-2">
              <Search className="w-4 h-4 text-signal" strokeWidth={1.75} aria-hidden="true" />
              <h2 className="text-[15px] font-semibold text-ink">
                Live RAG Probe: Contextual Chunking, BM25 &amp; Hybrid Retrieval
              </h2>
            </div>
            <span className="font-mono text-xs text-inkMuted">vector_store.py</span>
          </div>

          {!syllabusId ? (
            <div
              role="status"
              className="rounded-[16px] border border-dashed border-controlBorder p-5 text-xs text-inkMuted leading-relaxed"
            >
              Index or open a course first to test live BM25 chunk retrieval, relevance scores, and
              &lt;untrusted_context&gt; wrapping against your own uploaded PDF or syllabus.
            </div>
          ) : (
            <>
              <div className="rounded-[16px] bg-shellSurface p-3.5 shadow-[inset_0_0_0_1px_var(--cb-line)] space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-ink">
                      Re-Chunk Indexed Syllabus (Contextual Headers)
                    </p>
                    <p className="text-xs text-inkMuted">
                      Rebuild existing chunks with Anthropic-style{" "}
                      <code>[Course | Page | Heading]</code> prefixes without re-uploading your PDF.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-end gap-2">
                    <div className="flex flex-col gap-1">
                      <label htmlFor="rechunkSizeInput" className="font-mono text-[10px] uppercase text-inkMuted">
                        Chunk chars
                      </label>
                      <input
                        id="rechunkSizeInput"
                        type="number"
                        min={200}
                        max={2000}
                        step={50}
                        value={chunkSize}
                        onChange={(e) => setChunkSize(Number(e.target.value) || 600)}
                        className="cb-input w-24 h-9 text-xs font-mono"
                      />
                    </div>
                    <div className="flex flex-col gap-1">
                      <label htmlFor="rechunkOverlapInput" className="font-mono text-[10px] uppercase text-inkMuted">
                        Overlap
                      </label>
                      <input
                        id="rechunkOverlapInput"
                        type="number"
                        min={0}
                        max={500}
                        step={20}
                        value={overlap}
                        onChange={(e) => setOverlap(Number(e.target.value) || 0)}
                        className="cb-input w-20 h-9 text-xs font-mono"
                      />
                    </div>
                    <button
                      type="button"
                      onClick={handleRechunk}
                      disabled={rechunking}
                      className="cb-btn h-9 px-3.5 text-xs"
                    >
                      <RefreshCw
                        className={`w-3.5 h-3.5 ${rechunking ? "animate-spin" : ""}`}
                        strokeWidth={1.75}
                        aria-hidden="true"
                      />
                      {rechunking ? "Re-Chunking..." : "Re-Chunk Syllabus"}
                    </button>
                  </div>
                </div>
                {rechunkMessage && (
                  <div
                    role="status"
                    className="rounded-[12px] bg-[var(--cb-up-soft)] px-3 py-2 text-xs text-[var(--cb-up)] font-medium"
                  >
                    {rechunkMessage}
                  </div>
                )}
                {rechunkError && (
                  <div
                    role="alert"
                    className="flex items-start gap-2 rounded-[12px] bg-[var(--cb-down-soft)] px-3 py-2 text-xs text-[var(--cb-down)]"
                  >
                    <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={1.75} aria-hidden="true" />
                    <span>{rechunkError}</span>
                  </div>
                )}
              </div>

              <form onSubmit={handleRunLiveRetrieval} className="flex flex-wrap items-center gap-2">
                <label htmlFor="ragProbeQuery" className="sr-only">
                  Retrieval search query
                </label>
                <input
                  id="ragProbeQuery"
                  type="text"
                  required
                  value={queryText}
                  onChange={(e) => setQueryText(e.target.value)}
                  placeholder="Query topic, unit heading, or course section..."
                  className="cb-input flex-1 min-w-[200px] text-xs"
                />
                <select
                  aria-label="Retrieval strategy"
                  value={strategy}
                  onChange={(e) => {
                    const next = e.target.value as RetrievalStrategy;
                    setStrategy(next);
                    if (probeMode === "search" && hits !== null && queryText.trim()) {
                      void fetchLiveChunks(queryText.trim(), next);
                    }
                  }}
                  className="cb-input w-auto text-xs rounded-full px-3"
                >
                  <option value="contextual_bm25">Contextual Chunking (BM25)</option>
                  <option value="raw_bm25">Raw BM25 (No Context Header)</option>
                  <option value="hybrid">Hybrid (Contextual + Hash Vector)</option>
                </select>
                <select
                  aria-label="Top k chunks"
                  value={topK}
                  onChange={(e) => setTopK(Number(e.target.value) === 6 ? 6 : 4)}
                  className="cb-input w-auto text-xs rounded-full px-3"
                >
                  <option value={4}>top_k = 4 (Task/Eval)</option>
                  <option value={6}>top_k = 6 (Curriculum)</option>
                </select>
                <button
                  type="submit"
                  disabled={searching || !queryText.trim()}
                  className="cb-btn cb-btn-ink h-9 px-4 text-xs"
                >
                  {searching && probeMode === "search" ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" strokeWidth={2} aria-hidden="true" />
                  ) : (
                    <Search className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
                  )}
                  {searching && probeMode === "search"
                    ? "Ranking..."
                    : strategy === "raw_bm25"
                      ? "Search Raw BM25"
                      : strategy === "hybrid"
                        ? "Search Hybrid RAG"
                        : "Search Contextual Chunks"}
                </button>
                <button
                  type="button"
                  onClick={handleInspectAllChunks}
                  disabled={searching}
                  className="cb-btn h-9 px-3.5 text-xs"
                >
                  <Layers className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
                  Inspect All Chunks
                </button>
              </form>

              {searchError && (
                <div
                  role="alert"
                  className="flex items-start gap-2 rounded-[14px] bg-[var(--cb-down-soft)] px-3.5 py-2.5 text-xs text-[var(--cb-down)]"
                >
                  <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={1.75} aria-hidden="true" />
                  <span>{searchError}</span>
                </div>
              )}

              {hits &&
                (hits.length === 0 ? (
                  <div
                    role="status"
                    className="rounded-[14px] bg-[var(--cb-warn-soft)]/70 px-4 py-3 text-xs text-[var(--cb-warn)] shadow-[inset_0_0_0_1px_var(--cb-line)]"
                  >
                    <strong>0 relevant chunks matched</strong> under{" "}
                    <code>{STRATEGY_LABELS[strategy]}</code> &mdash; after stripping stopwords (
                    <code>what</code>, <code>is</code>, <code>how</code>, ...), no chunks scored
                    above <code>0.0</code>.
                  </div>
                ) : (
                  <div className="space-y-3">
                    <div className="font-mono text-xs text-inkMuted">
                      {probeMode === "browse"
                        ? `Showing ${hits.length} indexed chunk${hits.length === 1 ? "" : "s"} in storage order:`
                        : `Returned ${hits.length} chunk${hits.length === 1 ? "" : "s"} via ${STRATEGY_LABELS[strategy]}:`}
                    </div>
                    <ul className="space-y-2 max-h-64 overflow-y-auto pr-1">
                      {hits.map((h, idx) => {
                        const { header, body } = splitContextualChunk(h.text);
                        return (
                          <li
                            key={h.chunk_id}
                            className="rounded-[14px] bg-shellSurface p-3 space-y-1.5 shadow-[inset_0_0_0_1px_var(--cb-line)] text-xs"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2 font-mono">
                              <span className="font-semibold text-ink">
                                #{idx + 1} &middot; {h.page_or_section}
                              </span>
                              <span className="px-2 py-0.5 rounded-full bg-[var(--cb-up-soft)] text-[var(--cb-up)] font-semibold">
                                {probeMode === "browse"
                                  ? `chunk ${h.chunk_id.split(":")[1] ?? idx}`
                                  : strategy === "hybrid"
                                    ? `Hybrid = ${h.score}`
                                    : `${strategy === "raw_bm25" ? "Raw BM25" : "Contextual BM25"} = ${h.score}`}
                              </span>
                            </div>
                            {header ? (
                              <div className="inline-block rounded-md bg-[var(--cb-sea-soft)] px-2 py-0.5 font-mono text-[11px] font-medium text-[var(--cb-sea)]">
                                Contextual Header: [{header}]
                              </div>
                            ) : (
                              <div className="inline-block rounded-md bg-[var(--cb-warn-soft)] px-2 py-0.5 font-mono text-[11px] text-[var(--cb-warn)]">
                                Legacy chunk (no [Course | Page | Heading] prefix — click Re-Chunk Syllabus)
                              </div>
                            )}
                            <p className="text-inkMuted leading-relaxed line-clamp-3">{body}</p>
                          </li>
                        );
                      })}
                    </ul>

                    <div className="space-y-1">
                      <div className="font-mono text-xs uppercase tracking-wider text-inkMuted">
                        Wrapped Payload Passed Inside User Prompt
                      </div>
                      <pre className="rounded-[14px] bg-[#1E293B] text-[#F3F4F6] p-3 text-xs font-mono max-h-40 overflow-y-auto whitespace-pre-wrap">
                        {wrappedContextPreview}
                      </pre>
                    </div>
                  </div>
                ))}
            </>
          )}
            </GlassPane>
          </motion.div>
        )}

        {activeSubTab === "evals" && (
          <motion.div
            key="evals"
            role="tabpanel"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6, transition: { duration: 0.14 } }}
            transition={{ duration: 0.28, ease: CORBEL_EXPO }}
            className="space-y-4"
          >
            <GlassPane className="p-5 space-y-4" aria-label="Multi-Agent Evaluation Strategy">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-hairline">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-[var(--cb-up)]" strokeWidth={1.75} aria-hidden="true" />
                  <h2 className="text-[15px] font-semibold text-ink">
                    Are We Evaluating Our Models? (Runtime Guardrails + CI vs Golden Benchmarks)
                  </h2>
                </div>
                <span className="font-mono text-xs px-2.5 py-0.5 rounded-full bg-[var(--cb-up-soft)] text-[var(--cb-up)] font-semibold">
                  Honest Viva Audit
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="rounded-[16px] bg-[var(--cb-up-soft)]/70 p-4 space-y-1.5 shadow-[inset_0_0_0_1px_var(--cb-line)]">
                  <div className="text-xs font-semibold text-[var(--cb-up)] uppercase font-mono">
                    What We Evaluate Today (Implemented)
                  </div>
                  <p className="text-xs text-ink leading-relaxed">
                    Every LLM output passes runtime <strong>LLM-as-Critic reflection</strong>,{" "}
                    <strong>Pydantic schema validation + 1x auto-repair</strong>,{" "}
                    <strong>deterministic AST sandbox unit tests</strong> (capping score &le; 0.45
                    on test failure), topological DAG cycle checks, and 33 offline mocked{" "}
                    <code>pytest</code> workflow tests plus live SQLite telemetry metrics.
                  </p>
                </div>

                <div className="rounded-[16px] bg-[var(--cb-warn-soft)]/70 p-4 space-y-1.5 shadow-[inset_0_0_0_1px_var(--cb-line)]">
                  <div className="text-xs font-semibold text-[var(--cb-warn)] uppercase font-mono">
                    What Is Not Automated Yet (Golden-Set Model Evals)
                  </div>
                  <p className="text-xs text-ink leading-relaxed">
                    We do <strong>not</strong> yet run an automated live-LLM benchmark (such as RAGAS
                    faithfulness/precision@k or human-rubric grading correlation comparing Gemini vs
                    Groq on an annotated golden dataset). Unit tests use deterministic mocks to stay
                    fast and $0 in CI.
                  </p>
                </div>
              </div>

              {metrics && (
                <div className="grid grid-cols-2 xl:grid-cols-4 gap-3 pt-1">
                  <KpiTile
                    tone="sky"
                    label="Session LLM Calls"
                    value={<CountUp value={metrics.total_calls} />}
                    sublabel="Completed structured turns"
                  />
                  <KpiTile
                    tone="coral"
                    label="Critic Rejections"
                    value={<CountUp value={metrics.critic_rejections} />}
                    sublabel="Runtime Critic catches"
                  />
                  <KpiTile
                    tone="mint"
                    label="Cache Hit Rate"
                    value={
                      <CountUp
                        value={
                          metrics.total_calls > 0
                            ? (metrics.cache_hits / metrics.total_calls) * 100
                            : 0
                        }
                        format={(n) => `${Math.round(n)}%`}
                      />
                    }
                    sublabel={`${metrics.cache_hits} cached hits`}
                  />
                  <KpiTile
                    tone="lemon"
                    label="Avg Model Latency"
                    value={
                      <CountUp value={metrics.avg_latency_ms} format={(n) => `${Math.round(n)} ms`} />
                    }
                    sublabel="Measured end-to-end"
                  />
                </div>
              )}
            </GlassPane>

            <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
              <GlassPane className="xl:col-span-7 p-5 space-y-3" aria-label="Active Evaluation Layers">
                <h3 className="text-sm font-semibold text-ink">
                  5 Active Evaluation &amp; Guardrail Layers in This Codebase
                </h3>
                <ul className="space-y-2.5">
                  {AGENTIC_EVAL_LAYERS.map((layer) => (
                    <li
                      key={layer.id}
                      className="rounded-[16px] bg-shellSurface p-3.5 space-y-1.5 shadow-[inset_0_0_0_1px_var(--cb-line)] text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-ink">{layer.title}</span>
                        <span className="font-mono px-2 py-0.5 rounded-full bg-[var(--cb-primary-soft)] text-[var(--cb-primary-ink)] font-semibold">
                          {layer.category}
                        </span>
                      </div>
                      <p className="text-ink leading-relaxed">{layer.mechanism}</p>
                      <p className="text-inkMuted">
                        <strong className="text-ink">Catches:</strong> {layer.whatItCatches}
                      </p>
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {layer.files.map((f) => (
                          <span
                            key={f}
                            className="font-mono px-2 py-0.5 rounded-full bg-stone text-inkMuted"
                          >
                            {f}
                          </span>
                        ))}
                      </div>
                    </li>
                  ))}
                </ul>
              </GlassPane>

              <GlassPane
                className="xl:col-span-5 p-5 space-y-3"
                aria-label="Offline Golden-Set Model Benchmark Roadmap"
              >
                <div className="flex items-center gap-2">
                  <ShieldAlert
                    className="w-4 h-4 text-[var(--cb-warn)]"
                    strokeWidth={1.75}
                    aria-hidden="true"
                  />
                  <h3 className="text-sm font-semibold text-ink">
                    Next-Step Offline Model Evals (V2 Benchmark)
                  </h3>
                </div>
                <ul className="space-y-2.5">
                  {MODEL_BENCHMARK_GAPS.map((gap) => (
                    <li
                      key={gap.metric}
                      className="rounded-[16px] bg-shellSurface p-3.5 space-y-1.5 shadow-[inset_0_0_0_1px_var(--cb-line)] text-xs"
                    >
                      <div className="font-semibold text-ink">{gap.metric}</div>
                      <p className="text-inkMuted">{gap.target}</p>
                      <div className="rounded-[10px] bg-[var(--cb-warn-soft)]/70 px-2.5 py-1.5 text-[var(--cb-warn)]">
                        <strong>Current:</strong> {gap.currentStatus}
                      </div>
                      <p className="text-ink">
                        <strong>How to run:</strong> {gap.howToImplement}
                      </p>
                    </li>
                  ))}
                </ul>
              </GlassPane>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export interface BackendFlowNodeSpec {
  id: string;
  stepNumber: number;
  title: string;
  shortRole: string;
  layer:
    | "Client"
    | "Controller & Auth"
    | "Service Layer"
    | "RAG & SQLite"
    | "LangGraph Agent"
    | "Provider & Sandbox"
    | "Streaming Output";
  summary: string;
  inputOutput: string;
  files: string[];
  symbols: string[];
  guardrails: string[];
  x: number;
  y: number;
}

export interface BackendFlowEdgeSpec {
  id: string;
  source: string;
  target: string;
  label?: string;
  dashed?: boolean;
  highlight?: "critic" | "remedial" | "router";
}

export const BACKEND_FLOW_NODES: BackendFlowNodeSpec[] = [
  {
    id: "user_client",
    stepNumber: 1,
    title: "User & Next.js Studio Client",
    shortRole: "UI, JWT Session & SSE",
    layer: "Client",
    summary:
      "Authenticates users via /login, uploads syllabus PDFs or topics on /onboarding, renders the interactive Skill-Tree DAG and assignments on /studio/[curriculumId], and subscribes to live SSE telemetry.",
    inputOutput: "User actions -> JSON / FormData HTTP requests with Bearer JWT -> Rendered UI & DAG updates",
    files: [
      "frontend/src/lib/api-client.ts",
      "frontend/src/lib/sse-client.ts",
      "frontend/src/hooks/use-studio-session.ts",
    ],
    symbols: ["apiRequest", "subscribeTelemetryStream", "useStudioSession"],
    guardrails: [
      "Attaches Authorization: Bearer <JWT> on authenticated calls via apiRequest.",
      "Maps backend APIError envelopes uniformly to ApiRequestError.",
      "Enforces client pre-checks (.pdf extension, <= 10 MB) and DOMParser strict Mermaid SVG rendering.",
    ],
    x: 0,
    y: 120,
  },
  {
    id: "fastapi_auth",
    stepNumber: 2,
    title: "FastAPI Routers & Auth Guard",
    shortRole: "HTTP Validation & JWT",
    layer: "Controller & Auth",
    summary:
      "Thin feature-sliced APIRouter controllers validate Pydantic request schemas, enforce Bearer JWT authentication via get_current_user, and normalize domain errors into consistent APIError JSON responses.",
    inputOutput: "HTTP + Bearer JWT -> Validated Pydantic DTO + UserPublicDTO -> Domain Service call",
    files: [
      "backend/app/main.py",
      "backend/app/core/dependencies.py",
      "backend/app/core/security.py",
      "backend/app/modules/auth/router.py",
    ],
    symbols: ["create_app", "get_current_user", "verify_password", "decode_access_token"],
    guardrails: [
      "Per-user salted bcrypt password hashing and HS256 PyJWT verification.",
      "Uniform 401 INVALID_CREDENTIALS prevents email enumeration on login.",
      "register_exception_handlers converts AppError subclasses into {error: {code, message, details}}.",
    ],
    x: 290,
    y: 120,
  },
  {
    id: "domain_services",
    stepNumber: 3,
    title: "Domain Services (CSR Pattern)",
    shortRole: "Business Orchestration",
    layer: "Service Layer",
    summary:
      "Follows Controller -> Service -> Repository separation. SyllabusService, CurriculumService, AssignmentService, and ExplainerService verify resource ownership, gather RAG context, and invoke LangGraph workflows.",
    inputOutput: "UserPublicDTO + DTO payload -> Grounded syllabus context + Graph state -> Persisted DTOs",
    files: [
      "backend/app/modules/syllabus/service.py",
      "backend/app/modules/curriculum/service.py",
      "backend/app/modules/assignments/service.py",
      "backend/app/modules/explainer/service.py",
    ],
    symbols: ["SyllabusService", "CurriculumService", "AssignmentService", "ExplainerService"],
    guardrails: [
      "Strict ownership checks allow access only to resource owner or Teacher role.",
      "Depends on Repository and Runner abstractions via constructor injection (SOLID DIP).",
      "ExplainerService canonicalizes MP4 paths inside videos_dir to block path traversal.",
    ],
    x: 580,
    y: 120,
  },
  {
    id: "local_rag_sqlite",
    stepNumber: 4,
    title: "Offline RAG & SQLite Store",
    shortRole: "Chroma/BM25 + Async ORM",
    layer: "RAG & SQLite",
    summary:
      "Extracts overlapping ~600-char chunks from PDFs or topics offline via PyPDFParser and indexes/queries them with LocalBM25ChromaStore. Persists learners, DAGs, assignments, attempts, and misconceptions in SQLite.",
    inputOutput: "PDF/Topic or search query -> Top-k syllabus ChunkHits & cycle-checked DAG persistence",
    files: [
      "backend/app/providers/pdf_parser.py",
      "backend/app/providers/vector_store.py",
      "backend/app/modules/learners/repository.py",
      "backend/app/models/orm.py",
    ],
    symbols: ["PyPDFParser", "LocalBM25ChromaStore", "CurriculumDAGRepository", "save_dag"],
    guardrails: [
      "100% offline BM25 + Chroma indexing (zero external embedding API calls).",
      "Rejects empty/non-text PDFs with PDF_EXTRACTION_EMPTY.",
      "Validates topological acyclicity before saving or mutating DAG edges (409 DAG_CYCLE_DETECTED).",
    ],
    x: 580,
    y: 310,
  },
  {
    id: "profiler_agent",
    stepNumber: 5,
    title: "ProfilerAgent (Planner 1)",
    shortRole: "Diagnostic & Pace Profiler",
    layer: "LangGraph Agent",
    summary:
      "First node in build_curriculum_graph. Analyzes the learner's diagnostic quiz answers alongside grounded syllabus chunks to estimate diagnostic_score (0.0-1.0) and learning_pace (fast/moderate/foundational).",
    inputOutput: "diagnostic_qa + grounded_context -> ProfileAssessmentOutput -> Architect node",
    files: [
      "backend/app/modules/agents/graph.py",
      "backend/app/modules/agents/prompts.py",
      "backend/app/modules/agents/state.py",
    ],
    symbols: ["build_curriculum_graph", "profiler_node", "ProfileAssessmentOutput"],
    guardrails: [
      "Wraps syllabus chunks and user answers in <untrusted_context> tags via wrap_untrusted_context.",
      "Validated against Pydantic ProfileAssessmentOutput schema before passing downstream.",
    ],
    x: 880,
    y: 20,
  },
  {
    id: "architect_agent",
    stepNumber: 6,
    title: "CurriculumArchitectAgent (Planner 2)",
    shortRole: "Bloom-Ordered DAG Builder",
    layer: "LangGraph Agent",
    summary:
      "Constructs a prerequisite-ordered Skill-Tree DAG (nodes + directed edges) aligned to Bloom's Taxonomy levels and grounded citations. Re-runs automatically whenever the Critic requests revisions.",
    inputOutput: "Profile + context + critic_feedback -> CurriculumDraftOutput -> Critic audit",
    files: [
      "backend/app/modules/agents/graph.py",
      "backend/app/modules/agents/prompts.py",
      "backend/app/modules/agents/state.py",
    ],
    symbols: ["architect_node", "build_architect_prompts", "CurriculumDraftOutput"],
    guardrails: [
      "Records before/after Critic revision diffs (critic_diff telemetry) when regenerating.",
      "Node keys, dependencies, and Bloom levels strictly follow CurriculumDraftOutput JSON schema.",
    ],
    x: 1170,
    y: 20,
  },
  {
    id: "critic_agent",
    stepNumber: 7,
    title: "PedagogicalCriticAgent (Audit Loop)",
    shortRole: "Self-Correction Critic Gate",
    layer: "LangGraph Agent",
    summary:
      "Reviews both newly planned Curriculum DAGs and generated Assignments for syllabus grounding, Bloom progression, and rubric clarity. Rejections route back to the generator/architect up to MAX_CRITIC_REVISIONS = 2.",
    inputOutput: "CurriculumDraft or Assignment -> CriticAuditOutput (approved / feedback) -> Conditional edge",
    files: [
      "backend/app/modules/agents/graph.py",
      "backend/app/modules/agents/prompts.py",
    ],
    symbols: ["critic_node", "route_critic", "MAX_CRITIC_REVISIONS", "CriticAuditOutput"],
    guardrails: [
      "Bounded loop cap (MAX_CRITIC_REVISIONS = 2) guarantees termination without infinite loops.",
      "Emits transparent critic_rejected and critic_diff events into Glass-Box telemetry.",
    ],
    x: 1170,
    y: 210,
  },
  {
    id: "llm_router",
    stepNumber: 8,
    title: "Failover LLM Router & Cache",
    shortRole: "Gemini <-> Groq + SHA-256 Cache",
    layer: "Provider & Sandbox",
    summary:
      "Every agent invokes StructuredAgentRunner, which emits started/completed telemetry, retries malformed JSON once with schema errors, and delegates to FailoverCachedLLMRouter for SQLite SHA-256 caching and Gemini <-> Groq failover.",
    inputOutput: "Prompts + JSON schema -> SQLite llm_cache hit OR Gemini/Groq JSON -> Validated Pydantic DTO",
    files: [
      "backend/app/modules/agents/runner.py",
      "backend/app/providers/llm/router.py",
      "backend/app/providers/llm/gemini_adapter.py",
      "backend/app/providers/llm/groq_adapter.py",
    ],
    symbols: ["StructuredAgentRunner", "FailoverCachedLLMRouter", "wrap_untrusted_context"],
    guardrails: [
      "Deterministic SHA-256 prompt+schema hashing cuts repeat latency to ~0ms from SQLite cache.",
      "Automatic failover from Gemini (default gemini-3.5-flash-lite) to Groq on provider failure.",
      "Neutralizes closing </untrusted_context> tags to defend against indirect prompt injection.",
    ],
    x: 880,
    y: 380,
  },
  {
    id: "assignment_sandbox",
    stepNumber: 9,
    title: "AssignmentGenerator & AST Sandbox",
    shortRole: "Task Authoring & Safe Exec",
    layer: "Provider & Sandbox",
    summary:
      "build_assignment_graph generates Critic-verified conceptual, scenario, or Python coding tasks. When Python code is submitted, PythonSandboxRunner performs AST allowlist inspection before running unit tests in a timed subprocess.",
    inputOutput: "Selected node + answer -> GeneratedAssignmentOutput / SandboxResult (stdout, passed)",
    files: [
      "backend/app/modules/agents/graph.py",
      "backend/app/providers/sandbox/python_runner.py",
    ],
    symbols: ["build_assignment_graph", "PythonSandboxRunner", "_validate_ast"],
    guardrails: [
      "AST inspector allows only safe math/collections/re/json imports before code executes.",
      "Blocks eval, exec, open, __import__, dunder introspection (__subclasses__, __globals__).",
      "Terminates infinite loops after 3.0s timeout and caps stdout/stderr output.",
    ],
    x: 1470,
    y: 120,
  },
  {
    id: "evaluator_replanner",
    stepNumber: 10,
    title: "Evaluator & Adaptive Re-Planner",
    shortRole: "Grading & DAG Mutation",
    layer: "LangGraph Agent",
    summary:
      "build_evaluation_graph scores answers against the rubric and sandbox output, diagnoses misconceptions, and routes conditionally: score < 0.50 injects a remedial DAG branch + task; score >= 0.85 masters the node and unlocks dependents.",
    inputOutput: "Answer + sandbox output -> EvaluationDecisionOutput -> inject_remedial / unlock_next / continue",
    files: [
      "backend/app/modules/agents/graph.py",
      "backend/app/modules/assignments/service.py",
      "backend/app/modules/learners/repository.py",
    ],
    symbols: [
      "build_evaluation_graph",
      "evaluator_node",
      "replanner_remedial_node",
      "insert_remedial_node",
    ],
    guardrails: [
      "Deterministic guardrail: failed Python sandbox tests force passed=False and cap score <= 0.45.",
      "Remedial insertion re-wires DAG edges safely while running topological cycle checks.",
    ],
    x: 1770,
    y: 120,
  },
  {
    id: "sse_output",
    stepNumber: 11,
    title: "Live SSE Stream & Adapted Output",
    shortRole: "TelemetryBus, MD Packs & UI",
    layer: "Streaming Output",
    summary:
      "TelemetryBus broadcasts real-time agent lifecycle events over Server-Sent Events (/api/telemetry/stream/{session_id}) and stores metrics in SQLite while delivering updated DAGs, Mermaid slide decks, and Markdown export packs to the Studio.",
    inputOutput: "TelemetryService.emit & DB commit -> Live SSE frames + adapted DAG, slides, .md exports",
    files: [
      "backend/app/modules/telemetry/service.py",
      "backend/app/modules/telemetry/router.py",
      "backend/app/modules/explainer/service.py",
    ],
    symbols: ["TelemetryBus", "TelemetryService", "stream_telemetry", "export_markdown"],
    guardrails: [
      "Real measured SQLite counters (total_calls, critic_rejections, cache_hits, avg_latency_ms).",
      "Hybrid Explainer streams safe MP4 assets or generates grounded Mermaid slide decks cleanly.",
    ],
    x: 2070,
    y: 120,
  },
];

export const BACKEND_FLOW_EDGES: BackendFlowEdgeSpec[] = [
  { id: "e1", source: "user_client", target: "fastapi_auth", label: "HTTP + JWT" },
  { id: "e2", source: "fastapi_auth", target: "domain_services", label: "Validated DTO" },
  { id: "e3", source: "domain_services", target: "local_rag_sqlite", label: "BM25 + SQLite" },
  { id: "e4", source: "domain_services", target: "profiler_agent", label: "Start Graph" },
  { id: "e5", source: "profiler_agent", target: "architect_agent", label: "Learner Profile" },
  { id: "e6", source: "architect_agent", target: "critic_agent", label: "Draft DAG" },
  {
    id: "e7",
    source: "critic_agent",
    target: "architect_agent",
    label: "Reject / Revise (<=2x)",
    dashed: true,
    highlight: "critic",
  },
  { id: "e8", source: "critic_agent", target: "assignment_sandbox", label: "Approved" },
  { id: "e9", source: "assignment_sandbox", target: "evaluator_replanner", label: "Answer + Stdout" },
  {
    id: "e10",
    source: "evaluator_replanner",
    target: "local_rag_sqlite",
    label: "DAG Mutation",
    dashed: true,
    highlight: "remedial",
  },
  { id: "e11", source: "evaluator_replanner", target: "sse_output", label: "Adapted State" },
  {
    id: "e12",
    source: "profiler_agent",
    target: "llm_router",
    dashed: true,
    highlight: "router",
  },
  {
    id: "e13",
    source: "critic_agent",
    target: "llm_router",
    label: "StructuredRunner",
    dashed: true,
    highlight: "router",
  },
  {
    id: "e14",
    source: "evaluator_replanner",
    target: "llm_router",
    dashed: true,
    highlight: "router",
  },
  {
    id: "e15",
    source: "llm_router",
    target: "sse_output",
    label: "Telemetry Events",
    dashed: true,
    highlight: "router",
  },
];

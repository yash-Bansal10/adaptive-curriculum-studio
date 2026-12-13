# Adaptive Curriculum & Assignment Studio

An AI-powered, closed-loop **Multi-Agent Adaptive Learning Workbench** built with **FastAPI (`Controller -> Service -> Repository`)**, **LangGraph**, **100% offline Contextual RAG (`BM25 + ChromaDB`)**, and **Next.js 15 + React Flow**.

> Turn raw course syllabi or PDF handouts into a Bloom-ordered Skill-Tree DAG, Critic-audited assignments, AST-sandboxed Python grading, adaptive remedial branches, live Mermaid slide walkthroughs, and real-time Glass-Box telemetry at **$0 runtime cost**.

---

## Project Links & Deliverables

| Resource                                            | Link                                                                                                                                                        |
| :-------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Demo Video (Silent Captioned Walkthrough)** | [Watch Walkthrough Video](https://drive.google.com/file/d/1XGNS_PvWvO_8GF93snLzIONLJh6qvJhj/view?usp=sharing)                                                |
| **ESE Project Report (Word / Docs)**          | [Read Project Report](https://docs.google.com/document/d/1GMjllwTg6RTj3TXlG1EAF5E2KQLVpHJF/edit?usp=sharing&ouid=106463182806729513315&rtpof=true&sd=true)   |
| **Project Synopsis (15-Section Proposal)**    | [Read Project Synopsis](https://docs.google.com/document/d/1oQcCBjWqxw-ZiiOJ8lRPmh4aPj8zWjxS/edit?usp=sharing&ouid=106463182806729513315&rtpof=true&sd=true) |

---

## Key Capabilities

- **Offline Contextual RAG & Live Re-Chunking:** `PyPDFParser` extracts text from PDFs (`<= 10 MB`) or topic outlines into overlapping chunks prepended with Anthropic-style headers (`[Course: <title> | <page> | <heading>]`). Supports live in-place re-chunking (`POST /api/syllabus/{id}/rechunk`) and selectable retrieval modes (`contextual_bm25`, `raw_bm25`, and `hybrid` 64-dim cosine + BM25) with stopword & zero-overlap rejection.
- **Multi-Agent LangGraph Engine (3 Graphs · 7 Roles):**
  1. **ProfilerAgent** — generates 3 grounded diagnostic questions and calibrates learner pacing (`fast`, `moderate`, `foundational`).
  2. **CurriculumArchitectAgent** — builds a prerequisite-ordered Skill-Tree DAG checked topologically against cycles (`409 DAG_CYCLE_DETECTED`).
  3. **PedagogicalCriticAgent** — bounded reflection loop (`MAX_CRITIC_REVISIONS = 2`) auditing curricula and assignments while recording `Before -> Reason -> After` diffs.
  4. **AssignmentGeneratorAgent** — authors `Conceptual`, `Scenario`, and `Python Sandbox` exercises.
  5. **EvaluatorDiagnosticianAgent & AdaptiveReplannerAgent** — grades solutions (capping failed Python unit tests at `<= 0.45`), injects dashed **Remedial** nodes on `< 0.50`, and unlocks dependent modules at `>= 0.85`.
  6. **ExplainerAgent** — serves curated `.mp4` overviews safely (blocking path traversal) or generates 3–5 interactive Mermaid slides + downloadable `Teacher Pack (.md)` and `NotebookLM Pack (.md)` exports.
- **AST-Hardened Python Sandbox:** Statically validates code via `ast.parse` (blocking unsafe imports, `eval`, `exec`, `open`, `__import__`, and dunder calls) before running unit tests in an isolated `3.0s` subprocess.
- **Zero-Cost Dual-LLM Failover + Cache:** `FailoverCachedLLMRouter` checks SQLite `llm_cache` via SHA-256 prompt hashing (`0 ms` cache hits) and fails over automatically from **Google Gemini (`gemini-3.5-flash-lite`)** to **Groq (`llama-3.3-70b-versatile`)**, wrapped in `<untrusted_context>` anti-injection delimiters.
- **Viva & Glass-Box Explorers:** Persistent left sidebar (`Courses & Setup`, `Visual Graph`, `Assignment`, `Execution Logs`, `Backend`, `Agentic Flow`) featuring live SSE telemetry, an interactive 11-step Backend Request Flow inspector, KaTeX math equations, system prompt viewer, Live RAG Probe, and runtime Evals audit.

---

## Repository Structure

```text
adaptive-curriculum-studio/
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example
│   ├── pyproject.toml
│   ├── scripts/check_models.py        # Verify Gemini / Groq API connectivity
│   ├── app/
│   │   ├── main.py                    # FastAPI app, lifespan, CORS, AppError handler
│   │   ├── core/                      # config, async SQLite DB, bcrypt + HS256 JWT, DI
│   │   ├── models/orm.py              # 12 SQLAlchemy async tables
│   │   ├── modules/                   # auth, syllabus, learners, agents, curriculum, assignments, explainer, telemetry
│   │   └── providers/                 # pdf_parser, vector_store, llm failover, sandbox
│   └── tests/                         # 37 pytest unit & integration tests
└── frontend/
    ├── .env.example
    ├── package.json
    ├── src/
    │   ├── app/                       # /login, /onboarding, /studio/[curriculumId]
    │   ├── components/                # Sidebar, SkillTreeGraph, Assignment, Explainer, Logs, Backend, Agentic
    │   └── lib/                       # api-client, sse-client, architecture & math data
    └── tests/                         # Vitest unit suite
```

---

## Prerequisites

- **Git**
- **Python `>= 3.12`** and **`uv`** ([Install uv](https://docs.astral.sh/uv/getting-started/installation/))
- **Node.js `>= 18` (`20+` recommended)** and **`pnpm`** (`npm install -g pnpm`)
- Free API key from **[Google AI Studio](https://aistudio.google.com/)** (Gemini) and optionally **[Groq Console](https://console.groq.com/)** (automatic fallback)

---

## Local Setup & Running Instructions

### 1. Clone the Repository

```bash
git clone https://github.com/yash-Bansal10/adaptive-curriculum-studio.git
cd adaptive-curriculum-studio
```

### 2. Backend Setup (`backend/` — Terminal 1)

<details open>
<summary><strong>Windows (PowerShell)</strong></summary>

```powershell
cd backend
Copy-Item .env.example .env
```

Edit `backend/.env` and set your keys and JWT secret:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GROQ_API_KEY=your_groq_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
GROQ_MODEL=llama-3.3-70b-versatile
JWT_SECRET_KEY=replace-with-32-plus-char-random-secret
```

Install dependencies, verify model access, and start FastAPI on port `8000`:

```powershell
uv sync
uv run python scripts/check_models.py
uv run uvicorn app.main:app --reload --port 8000
```

</details>

<details>
<summary><strong>macOS / Linux (Bash)</strong></summary>

```bash
cd backend
cp .env.example .env
# Add GEMINI_API_KEY, GROQ_API_KEY, and JWT_SECRET_KEY inside backend/.env
uv sync
uv run python scripts/check_models.py
uv run uvicorn app.main:app --reload --port 8000
```

</details>

> Backend API runs at **http://127.0.0.1:8000** (Health check: **http://127.0.0.1:8000/api/health**). Keep this terminal open.

### 3. Frontend Setup (`frontend/` — Terminal 2)

Open a **second terminal** from the repository root:

<details open>
<summary><strong>Windows (PowerShell)</strong></summary>

```powershell
cd frontend
Copy-Item .env.example .env.local
pnpm install
pnpm dev
```

</details>

<details>
<summary><strong>macOS / Linux (Bash)</strong></summary>

```bash
cd frontend
cp .env.example .env.local
pnpm install
pnpm dev
```

</details>

Open **http://localhost:3000** in Chrome or Edge, register as a **Student** or **Teacher**, and index your first course outline or PDF!

*(Note: On Windows, if you run `pnpm build` and later return to `pnpm dev`, remove `frontend/.next` first so dev and production chunk manifests do not conflict.)*

---

## Verification & Testing

Run both verification suites from separate directories:

```powershell
# Backend tests (37 unit & integration tests) + Ruff lint
cd backend
uv run pytest -v
uv run ruff check app tests

# Frontend unit tests (6 Vitest tests), TypeScript check, ESLint & production build
cd ..\frontend
pnpm test
pnpm exec tsc --noEmit
pnpm lint
pnpm build
```

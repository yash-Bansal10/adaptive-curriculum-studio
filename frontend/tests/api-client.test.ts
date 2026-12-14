import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiRequestError, apiRequest, normalizeApiBaseUrl } from "@/lib/api-client";
import { clearAuthSession, setAuthSession } from "@/lib/auth-storage";
import { getNodeStatusMeta, layoutDAGNodes } from "@/lib/dag-layout";
import {
  AGENTIC_EVAL_LAYERS,
  AGENTIC_FLOW_EDGES,
  AGENTIC_FLOW_NODES,
  AGENT_PROMPT_SPECS,
  MODEL_BENCHMARK_GAPS,
} from "@/lib/agentic-flow-data";
import { BACKEND_FLOW_EDGES, BACKEND_FLOW_NODES } from "@/lib/backend-architecture";
import type { DAGNodeDTO } from "@/types/api";

describe("apiRequest and auth storage", () => {
  beforeEach(() => {
    clearAuthSession();
    vi.restoreAllMocks();
  });

  it("attaches Bearer JWT header when session exists", async () => {
    setAuthSession("jwt-123", {
      id: "u1",
      email: "s@kiet.edu",
      full_name: "Student",
      role: "student",
      created_at: "2026-12-10T00:00:00Z",
    });

    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: "ok" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    const res = await apiRequest<{ status: string }>("/api/health");
    expect(res.status).toBe("ok");

    const [, init] = fetchMock.mock.calls[0];
    const headers = init.headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer jwt-123");
    expect(headers.get("Content-Type")).toBe("application/json");
  });

  it("throws structured ApiRequestError on backend error envelope", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({
        error: {
          code: "EMAIL_ALREADY_EXISTS",
          message: "Account already exists.",
        },
      }),
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiRequest("/api/auth/register", { method: "POST" })).rejects.toMatchObject({
      name: "ApiRequestError",
      code: "EMAIL_ALREADY_EXISTS",
      status: 409,
      message: "Account already exists.",
    } satisfies Partial<ApiRequestError>);
  });

  it("strips trailing slashes and whitespace from API base URL", () => {
    expect(
      normalizeApiBaseUrl("https://adaptive-curriculum-studio.onrender.com/// \n"),
    ).toBe("https://adaptive-curriculum-studio.onrender.com");
    expect(normalizeApiBaseUrl(undefined)).toBe("http://localhost:8000");
  });
});

describe("dag-layout helpers", () => {
  const nodes: DAGNodeDTO[] = [
    {
      node_key: "n1",
      title: "Foundations",
      description: "Core",
      bloom_level: "Understand",
      status: "mastered",
      mastery_score: 0.9,
      is_remedial: false,
      source_citation: "Unit 1",
      order_index: 0,
    },
    {
      node_key: "n2",
      title: "Application",
      description: "Apply",
      bloom_level: "Apply",
      status: "active",
      mastery_score: 0.3,
      is_remedial: false,
      source_citation: "Unit 2",
      order_index: 1,
    },
    {
      node_key: "n2_remedial",
      title: "Remedial Drill",
      description: "Fix gap",
      bloom_level: "Understand",
      status: "remedial",
      mastery_score: 0.0,
      is_remedial: true,
      source_citation: "Adaptive Remediation",
      order_index: 2,
    },
  ];

  it("places dependent nodes further right along x axis", () => {
    const laid = layoutDAGNodes(nodes, [
      { source_node_key: "n1", target_node_key: "n2" },
      { source_node_key: "n2", target_node_key: "n2_remedial" },
    ]);
    const pos = Object.fromEntries(laid.map((p) => [p.node.node_key, p.x]));
    expect(pos.n1).toBeLessThan(pos.n2);
    expect(pos.n2).toBeLessThan(pos.n2_remedial);
  });

  it("maps remedial and mastered statuses to distinct visual styles", () => {
    expect(getNodeStatusMeta("mastered", false).label).toBe("Mastered");
    expect(getNodeStatusMeta("remedial", true).borderClass).toContain("border-dashed");
  });
});

describe("backend-architecture flow graph", () => {
  it("defines sequential steps and valid edge endpoints", () => {
    const ids = new Set(BACKEND_FLOW_NODES.map((n) => n.id));
    expect(ids.size).toBe(BACKEND_FLOW_NODES.length);
    expect(BACKEND_FLOW_NODES.map((n) => n.stepNumber)).toEqual(
      BACKEND_FLOW_NODES.map((_, idx) => idx + 1),
    );
    for (const edge of BACKEND_FLOW_EDGES) {
      expect(ids.has(edge.source)).toBe(true);
      expect(ids.has(edge.target)).toBe(true);
    }
    for (const node of BACKEND_FLOW_NODES) {
      expect(node.files.length).toBeGreaterThan(0);
      expect(node.guardrails.length).toBeGreaterThan(0);
    }
  });
});

describe("agentic-flow-data pipeline graph", () => {
  it("defines sequential RAG/prompt stages, valid edges, and agent prompt specs", () => {
    const ids = new Set(AGENTIC_FLOW_NODES.map((n) => n.id));
    expect(ids.size).toBe(AGENTIC_FLOW_NODES.length);
    expect(AGENTIC_FLOW_NODES.map((n) => n.stepNumber)).toEqual(
      AGENTIC_FLOW_NODES.map((_, idx) => idx + 1),
    );
    for (const edge of AGENTIC_FLOW_EDGES) {
      expect(ids.has(edge.source)).toBe(true);
      expect(ids.has(edge.target)).toBe(true);
    }
    expect(AGENT_PROMPT_SPECS.length).toBeGreaterThanOrEqual(6);
    for (const spec of AGENT_PROMPT_SPECS) {
      expect(spec.systemPrompt.length).toBeGreaterThan(20);
      expect(spec.outputSchema.length).toBeGreaterThan(0);
    }
    const formulaIds = ["chunking", "vector_index", "bm25_rerank"];
    for (const id of formulaIds) {
      const stage = AGENTIC_FLOW_NODES.find((n) => n.id === id);
      expect(stage?.formulas?.length ?? 0).toBeGreaterThanOrEqual(2);
    }
    expect(AGENTIC_EVAL_LAYERS.length).toBeGreaterThanOrEqual(5);
    expect(MODEL_BENCHMARK_GAPS.length).toBeGreaterThanOrEqual(3);
  });
});

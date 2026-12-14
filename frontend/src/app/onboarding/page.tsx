"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, BookOpen, FileUp, Loader2, X } from "lucide-react";
import { AgenticFlowExplorer } from "@/components/agentic/AgenticFlowExplorer";
import { BackendFlowExplorer } from "@/components/backend/BackendFlowExplorer";
import { type SidebarSection, StudioSidebar } from "@/components/layout/StudioSidebar";
import { TopBar } from "@/components/layout/TopBar";
import { GlassPane, RiseTitle, Segmented } from "@/components/ui/corbel-primitives";
import { CourseIndexLedger } from "@/components/onboarding/CourseIndexLedger";
import { DiagnosticPanel, type DiagnosticSkipMode } from "@/components/onboarding/DiagnosticPanel";
import { ApiRequestError, apiRequest } from "@/lib/api-client";
import { getAccessToken, getStoredUser } from "@/lib/auth-storage";
import { subscribeTelemetryStream } from "@/lib/sse-client";
import type {
  CurriculumDAGDTO,
  DiagnosticQuestionItem,
  DiagnosticResponse,
  SyllabusDTO,
  TelemetryEventDTO,
  UserPublicDTO,
} from "@/types/api";

const MAX_PDF_BYTES = 10 * 1024 * 1024;

export default function OnboardingPage() {
  const router = useRouter();
  const [authReady, setAuthReady] = useState(false);
  const [sidebarSection, setSidebarSection] = useState<"setup" | "backend" | "agentic">("setup");
  const [user, setUser] = useState<UserPublicDTO | null>(null);
  const [existingCurricula, setExistingCurricula] = useState<CurriculumDAGDTO[]>([]);
  const [loadingList, setLoadingList] = useState(true);
  const [listError, setListError] = useState<string | null>(null);

  const [inputMode, setInputMode] = useState<"topic" | "pdf">("topic");
  const [title, setTitle] = useState("");
  const [topicText, setTopicText] = useState("");
  const [pdfFile, setPdfFile] = useState<File | null>(null);

  const [ingestStage, setIngestStage] = useState<"idle" | "indexing" | "diagnostic">("idle");
  const [generatingDag, setGeneratingDag] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [syllabus, setSyllabus] = useState<SyllabusDTO | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [questions, setQuestions] = useState<DiagnosticQuestionItem[] | null>(null);
  const [liveEvents, setLiveEvents] = useState<TelemetryEventDTO[]>([]);
  const sseUnsubRef = useRef<(() => void) | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const token = getAccessToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    setUser(getStoredUser());
    setAuthReady(true);

    apiRequest<CurriculumDAGDTO[]>("/api/curriculum")
      .then((list) => {
        setExistingCurricula(list);
        setListError(null);
      })
      .catch((err) => {
        setListError(
          err instanceof ApiRequestError ? err.message : "Could not load saved courses.",
        );
      })
      .finally(() => setLoadingList(false));

    return () => {
      sseUnsubRef.current?.();
      abortRef.current?.abort();
    };
  }, [router]);

  function formatApiError(err: unknown, fallback: string): string {
    if (err instanceof ApiRequestError) {
      const providerErrors = (err.details as { provider_errors?: string[] } | undefined)
        ?.provider_errors;
      return providerErrors?.length
        ? `${err.message} (${providerErrors.join(" | ")})`
        : err.message;
    }
    return fallback;
  }

  function handlePdfChange(file: File | null) {
    setError(null);
    if (!file) {
      setPdfFile(null);
      return;
    }
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Only text-extractable .pdf files are supported.");
      setPdfFile(null);
      return;
    }
    if (file.size > MAX_PDF_BYTES) {
      setError("Selected PDF exceeds the 10 MB limit. Choose a smaller syllabus file.");
      setPdfFile(null);
      return;
    }
    setPdfFile(file);
  }

  async function handleIngestAndDiagnostic(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (inputMode === "topic" && topicText.trim().length < 10) {
      setError("Enter at least 10 characters describing your course topics.");
      return;
    }
    if (inputMode === "pdf" && !pdfFile) {
      setError("Select a text-extractable PDF file (up to 10 MB).");
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setIngestStage("indexing");

    try {
      let ingested: SyllabusDTO;
      if (inputMode === "pdf" && pdfFile) {
        const form = new FormData();
        form.append("title", title.trim() || pdfFile.name.replace(/\.pdf$/i, ""));
        form.append("file", pdfFile);
        ingested = await apiRequest<SyllabusDTO>("/api/syllabus/ingest", {
          method: "POST",
          body: form,
          signal: controller.signal,
        });
      } else {
        ingested = await apiRequest<SyllabusDTO>("/api/syllabus/ingest", {
          method: "POST",
          body: JSON.stringify({
            title: title.trim() || "Custom Course",
            topic_text: topicText.trim(),
          }),
          signal: controller.signal,
        });
      }
      setSyllabus(ingested);
      setIngestStage("diagnostic");

      const diag = await apiRequest<DiagnosticResponse>("/api/curriculum/diagnostic", {
        method: "POST",
        body: JSON.stringify({ syllabus_id: ingested.id }),
        signal: controller.signal,
      });
      setSessionId(diag.session_id);
      setQuestions(diag.questions);
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError(formatApiError(err, "Syllabus indexing or diagnostic quiz generation failed."));
      }
    } finally {
      setIngestStage("idle");
    }
  }

  async function handleGenerateCurriculum(
    answers: { question_id: string; question: string; answer: string }[],
    diagnosticMode: DiagnosticSkipMode = "standard",
  ) {
    if (!syllabus || !sessionId) return;
    setError(null);
    setGeneratingDag(true);
    setLiveEvents([]);

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    sseUnsubRef.current?.();
    sseUnsubRef.current = subscribeTelemetryStream(
      sessionId,
      (ev) => setLiveEvents((prev) => [...prev, ev]),
      () => {},
    );

    try {
      const dag = await apiRequest<CurriculumDAGDTO>("/api/curriculum/generate", {
        method: "POST",
        body: JSON.stringify({
          syllabus_id: syllabus.id,
          session_id: sessionId,
          diagnostic_answers: answers,
          diagnostic_mode: diagnosticMode,
        }),
        signal: controller.signal,
      });
      sseUnsubRef.current?.();
      router.push(`/studio/${dag.id}`);
    } catch (err) {
      sseUnsubRef.current?.();
      if ((err as Error).name !== "AbortError") {
        setError(formatApiError(err, "Curriculum generation failed. Please try again."));
      }
      setGeneratingDag(false);
    }
  }

  function handleResetSyllabus() {
    sseUnsubRef.current?.();
    abortRef.current?.abort();
    setQuestions(null);
    setSyllabus(null);
    setLiveEvents([]);
    setError(null);
  }

  if (!authReady) {
    return (
      <main className="min-h-screen flex items-center justify-center text-sm text-inkMuted">
        Verifying session...
      </main>
    );
  }

  const currentStep = !questions ? 1 : generatingDag ? 3 : 2;
  const primaryCurriculumId = existingCurricula[0]?.id ?? null;
  const activeSyllabusId = syllabus?.id ?? existingCurricula[0]?.syllabus_id ?? null;
  const activeQueryTitle = syllabus?.title ?? existingCurricula[0]?.title ?? "";

  function handleSidebarSelect(section: SidebarSection) {
    if (section === "backend" || section === "agentic") {
      setSidebarSection(section);
      return;
    }
    if (section === "setup") {
      setSidebarSection("setup");
      return;
    }
    if (primaryCurriculumId) {
      router.push(`/studio/${primaryCurriculumId}?tab=${section}`);
    }
  }

  return (
    <div className="min-h-screen flex flex-col">
      <TopBar user={user} />

      <div className="flex-1 w-full max-w-[100rem] mx-auto px-4 sm:px-6 pb-8 pt-2 flex flex-col lg:flex-row gap-4 min-w-0">
        <StudioSidebar
          activeSection={sidebarSection}
          onSelectSection={handleSidebarSelect}
          studioCurriculumId={primaryCurriculumId}
        />

        {sidebarSection === "backend" ? (
          <main className="flex-1 min-w-0 flex flex-col">
            <BackendFlowExplorer />
          </main>
        ) : sidebarSection === "agentic" ? (
          <main className="flex-1 min-w-0 flex flex-col">
            <AgenticFlowExplorer
              syllabusId={activeSyllabusId}
              defaultQuery={activeQueryTitle}
            />
          </main>
        ) : (
          <main className="flex-1 min-w-0 grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
            <GlassPane className="lg:col-span-8 p-6 sm:p-8 min-w-0">
              <div className="max-w-3xl">
                <div className="pb-5 mb-6 border-b border-hairline space-y-3">
                  <RiseTitle
                    text="Syllabus Ingestion & Diagnostic Setup"
                    className="text-xl sm:text-2xl"
                  />
                  <ol
                    aria-label="Setup steps"
                    className="flex flex-wrap items-center gap-2 text-xs font-mono"
                  >
                    {[
                      { step: 1, label: "1. Index Syllabus" },
                      { step: 2, label: "2. Diagnostic Check" },
                      { step: 3, label: "3. Build Skill-Tree" },
                    ].map((item) => (
                      <li
                        key={item.step}
                        aria-current={currentStep === item.step ? "step" : undefined}
                        className={`px-3 py-1 rounded-full transition-colors ${
                          currentStep === item.step
                            ? "bg-shell text-[var(--cb-on-pill)] font-semibold"
                            : currentStep > item.step
                              ? "bg-[var(--cb-up-soft)] text-[var(--cb-up)] font-semibold"
                              : "bg-stone text-inkMuted"
                        }`}
                      >
                        {item.label}
                      </li>
                    ))}
                  </ol>
                </div>

                {error && (
                  <div
                    role="alert"
                    className="mb-5 flex items-start gap-2.5 rounded-[14px] bg-[var(--cb-down-soft)] px-4 py-3 text-xs font-medium text-[var(--cb-down)]"
                  >
                    <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={1.75} aria-hidden="true" />
                    <span>{error}</span>
                  </div>
                )}

                {!questions ? (
                  <form onSubmit={handleIngestAndDiagnostic} className="space-y-5">
                    <Segmented
                      small
                      label="Syllabus input source"
                      items={[
                        { id: "topic", label: "Enter Topic / Outline" },
                        { id: "pdf", label: "PDF Upload (<=10 MB)" },
                      ]}
                      value={inputMode}
                      onChange={(m) => {
                        setInputMode(m);
                        setError(null);
                      }}
                    />

                    <div>
                      <label htmlFor="courseTitle" className="block text-xs font-semibold text-inkMuted mb-1.5">
                        Course / Subject Title
                      </label>
                      <input
                        id="courseTitle"
                        type="text"
                        required={inputMode === "topic"}
                        value={title}
                        onChange={(e) => setTitle(e.target.value)}
                        placeholder="e.g., Graph Traversal & Shortest Paths"
                        className="cb-input text-sm"
                      />
                    </div>

                    {inputMode === "topic" ? (
                      <div>
                        <label htmlFor="topicText" className="block text-xs font-semibold text-inkMuted mb-1.5">
                          Syllabus Units or Concept Outline
                        </label>
                        <textarea
                          id="topicText"
                          required
                          minLength={10}
                          rows={6}
                          value={topicText}
                          onChange={(e) => setTopicText(e.target.value)}
                          placeholder="Paste syllabus units, lecture notes, or core algorithms..."
                          className="cb-input text-sm"
                        />
                      </div>
                    ) : (
                      <div className="space-y-2.5">
                        <label htmlFor="pdfUpload" className="block text-xs font-semibold text-inkMuted">
                          Text-Extractable Syllabus PDF (max 10 MB)
                        </label>
                        <input
                          id="pdfUpload"
                          type="file"
                          accept="application/pdf,.pdf"
                          onChange={(e) => handlePdfChange(e.target.files?.[0] ?? null)}
                          className="block w-full text-xs text-inkMuted file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:bg-shell file:text-[var(--cb-on-pill)] file:font-semibold hover:file:opacity-90 cursor-pointer"
                        />
                        {pdfFile && (
                          <div className="inline-flex items-center gap-2 rounded-full bg-stone px-3 py-1.5 text-xs text-ink">
                            <FileUp className="w-3.5 h-3.5 text-signal" strokeWidth={1.75} aria-hidden="true" />
                            <span className="font-mono">
                              {pdfFile.name} ({Math.max(1, Math.round(pdfFile.size / 1024))} KB)
                            </span>
                            <button
                              type="button"
                              onClick={() => setPdfFile(null)}
                              aria-label="Clear selected PDF"
                              className="text-inkMuted hover:text-ink"
                            >
                              <X className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
                            </button>
                          </div>
                        )}
                      </div>
                    )}

                    <div className="flex flex-wrap items-center gap-3 pt-1">
                      <button
                        type="submit"
                        disabled={ingestStage !== "idle"}
                        className="cb-btn cb-btn-ink h-10 px-5 text-sm"
                      >
                        {ingestStage !== "idle" ? (
                          <Loader2 className="w-4 h-4 animate-spin" strokeWidth={2} aria-hidden="true" />
                        ) : (
                          <BookOpen className="w-4 h-4" strokeWidth={1.75} aria-hidden="true" />
                        )}
                        {ingestStage === "indexing"
                          ? "Step 1/2: Indexing syllabus chunks..."
                          : ingestStage === "diagnostic"
                            ? "Step 2/2: Generating diagnostic quiz..."
                            : "Index Syllabus & Start Diagnostic"}
                      </button>
                      {ingestStage !== "idle" && (
                        <button
                          type="button"
                          onClick={() => abortRef.current?.abort()}
                          className="cb-btn cb-btn-ghost h-9 px-3 text-xs"
                        >
                          Cancel
                        </button>
                      )}
                    </div>
                  </form>
                ) : (
                  <div className="space-y-5">
                    {syllabus && (
                      <div className="flex flex-wrap items-center justify-between gap-2 rounded-[14px] bg-[var(--cb-up-soft)] px-4 py-2.5 text-xs text-[var(--cb-up)]">
                        <span>
                          Indexed <strong>{syllabus.title}</strong> ({syllabus.chunk_count} local RAG
                          chunks)
                        </span>
                        <button
                          type="button"
                          onClick={handleResetSyllabus}
                          className="font-semibold underline hover:opacity-80"
                        >
                          Change syllabus
                        </button>
                      </div>
                    )}
                    <DiagnosticPanel
                      questions={questions}
                      submitting={generatingDag}
                      liveEvents={liveEvents}
                      onSubmit={handleGenerateCurriculum}
                      onCancel={() => abortRef.current?.abort()}
                    />
                  </div>
                )}
              </div>
            </GlassPane>

            <CourseIndexLedger
              curricula={existingCurricula}
              loading={loadingList}
              error={listError}
            />
          </main>
        )}
      </div>
    </div>
  );
}

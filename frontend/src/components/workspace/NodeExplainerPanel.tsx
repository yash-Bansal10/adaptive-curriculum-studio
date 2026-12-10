"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, ChevronLeft, ChevronRight, Film, Presentation, RefreshCw } from "lucide-react";
import { API_BASE_URL, ApiRequestError, apiRequest } from "@/lib/api-client";
import type { ExplainerResponseDTO } from "@/types/api";

interface MermaidDiagramProps {
  chart: string;
}

function SafeMermaidDiagram({ chart }: MermaidDiagramProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [renderFailed, setRenderFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setRenderFailed(false);

    async function draw() {
      if (!chart.trim() || !containerRef.current) return;
      try {
        const { default: mermaid } = await import("mermaid");
        mermaid.initialize({
          startOnLoad: false,
          theme: "neutral",
          securityLevel: "strict",
        });
        const id = `mmd-${Math.random().toString(36).slice(2, 10)}`;
        const { svg } = await mermaid.render(id, chart);
        if (cancelled || !containerRef.current) return;

        const doc = new DOMParser().parseFromString(svg, "image/svg+xml");
        const svgEl = doc.documentElement;
        if (svgEl.tagName.toLowerCase() !== "svg") {
          setRenderFailed(true);
          return;
        }
        containerRef.current.replaceChildren(document.importNode(svgEl, true));
      } catch {
        if (!cancelled) setRenderFailed(true);
      }
    }

    void draw();
    return () => {
      cancelled = true;
    };
  }, [chart]);

  if (renderFailed) {
    return (
      <pre className="rounded-[14px] bg-stone p-3.5 text-xs font-mono text-ink overflow-x-auto">
        <code>{chart}</code>
      </pre>
    );
  }

  return (
    <div
      ref={containerRef}
      className="rounded-[16px] bg-white p-4 overflow-x-auto flex justify-center shadow-[inset_0_0_0_1px_var(--cb-line)] [&>svg]:max-w-full [&>svg]:h-auto"
    />
  );
}

interface NodeExplainerPanelProps {
  curriculumId: string;
  nodeKey: string;
  sessionId: string;
}

export function NodeExplainerPanel({
  curriculumId,
  nodeKey,
  sessionId,
}: NodeExplainerPanelProps) {
  const [data, setData] = useState<ExplainerResponseDTO | null>(null);
  const [slideIdx, setSlideIdx] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [videoError, setVideoError] = useState(false);
  const [reloadNonce, setReloadNonce] = useState(0);

  const retryLoad = useCallback(() => {
    setReloadNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    setVideoError(false);
    setSlideIdx(0);

    async function fetchExplainer() {
      try {
        const res = await apiRequest<ExplainerResponseDTO>(
          `/api/explainer/${curriculumId}/nodes/${encodeURIComponent(nodeKey)}?session_id=${encodeURIComponent(sessionId)}`,
        );
        if (!cancelled) setData(res);
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof ApiRequestError
              ? err.message
              : "Failed to load node explainer walkthrough.",
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void fetchExplainer();
    return () => {
      cancelled = true;
    };
  }, [curriculumId, nodeKey, sessionId, reloadNonce]);

  const slides = data?.mode === "live_slides" ? data.slides : [];
  const activeSlide = slides[slideIdx];

  useEffect(() => {
    if (loading || error || slides.length <= 1) return;

    function onWindowKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target?.isContentEditable) {
        return;
      }
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        setSlideIdx((i) => Math.max(0, i - 1));
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        setSlideIdx((i) => Math.min(slides.length - 1, i + 1));
      }
    }

    window.addEventListener("keydown", onWindowKeyDown);
    return () => window.removeEventListener("keydown", onWindowKeyDown);
  }, [error, loading, slides.length]);

  if (loading) {
    return (
      <div
        className="space-y-3 py-2"
        role="status"
        aria-busy="true"
        aria-label="Loading explainer walkthrough"
      >
        <div className="h-6 w-2/3 rounded-[12px] bg-stone animate-pulse" />
        <div className="h-44 rounded-[18px] bg-stone animate-pulse" />
        <div className="h-12 rounded-[14px] bg-stone animate-pulse" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="rounded-[18px] bg-[var(--cb-down-soft)] p-4 space-y-3">
        <div className="flex items-start gap-2 text-xs font-medium text-[var(--cb-down)]">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={1.75} aria-hidden="true" />
          <span>{error ?? "Explainer unavailable."}</span>
        </div>
        <button type="button" onClick={retryLoad} className="cb-btn h-8 px-3 text-xs">
          <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
          Retry Explainer
        </button>
      </div>
    );
  }

  if (data.mode === "notebooklm_video" && data.video_url) {
    return (
      <figure className="space-y-4">
        <div className="inline-flex items-center gap-1.5 rounded-full bg-[var(--cb-primary-soft)] px-3 py-1 text-xs font-semibold text-[var(--cb-primary-ink)]">
          <Film className="w-4 h-4" strokeWidth={1.75} aria-hidden="true" />
          Curated Video Overview
        </div>

        {videoError ? (
          <div className="rounded-[18px] bg-[var(--cb-down-soft)] p-4 space-y-2 text-xs text-[var(--cb-down)]">
            <p>Unable to stream the overview video right now.</p>
            <button
              type="button"
              onClick={() => {
                setVideoError(false);
                retryLoad();
              }}
              className="cb-btn h-8 px-3 text-xs"
            >
              <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
              Reload Video
            </button>
          </div>
        ) : (
          <video
            controls
            onError={() => setVideoError(true)}
            className="w-full rounded-[18px] bg-black aspect-video shadow-[var(--cb-shadow-lift)]"
            src={`${API_BASE_URL}${data.video_url}`}
          >
            <track kind="captions" src="data:text/vtt;charset=utf-8,WEBVTT" label="Transcript below" />
          </video>
        )}

        <figcaption className="rounded-[16px] bg-shellSurface p-3.5 text-xs text-ink leading-relaxed shadow-[inset_0_0_0_1px_var(--cb-line)]">
          <strong className="font-semibold">Video Overview Transcript: </strong>
          {data.summary}
        </figcaption>
      </figure>
    );
  }

  if (slides.length === 0) {
    return (
      <div className="rounded-[18px] border border-dashed border-controlBorder p-5 space-y-3 text-xs text-inkMuted">
        <p>No visual walkthrough slides were generated for this module yet.</p>
        <button type="button" onClick={retryLoad} className="cb-btn h-8 px-3 text-xs">
          <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
          Regenerate Walkthrough
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-inkMuted">
          <Presentation className="w-4 h-4 text-signal" strokeWidth={1.75} aria-hidden="true" />
          Interactive Visual Walkthrough
        </div>
        <div className="flex items-center gap-1.5">
          <span className="hidden sm:inline text-xs text-inkMuted mr-1">Use &larr; / &rarr;</span>
          <button
            type="button"
            disabled={slideIdx === 0}
            onClick={() => setSlideIdx((i) => Math.max(0, i - 1))}
            className="cb-btn h-8 w-8 px-0 justify-center"
            aria-label="Previous slide"
          >
            <ChevronLeft className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
          </button>
          <span className="text-xs font-mono text-inkMuted tabular-nums px-2">
            {slideIdx + 1} / {slides.length}
          </span>
          <button
            type="button"
            disabled={slideIdx >= slides.length - 1}
            onClick={() => setSlideIdx((i) => Math.min(slides.length - 1, i + 1))}
            className="cb-btn h-8 w-8 px-0 justify-center"
            aria-label="Next slide"
          >
            <ChevronRight className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
          </button>
        </div>
      </div>

      {activeSlide && (
        <div className="rounded-[20px] bg-shellSurface p-5 space-y-4 shadow-[inset_0_0_0_1px_var(--cb-line)]">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <h3 className="text-base font-semibold text-ink">{activeSlide.title}</h3>
            {activeSlide.source_citation && (
              <span className="font-mono text-xs px-2.5 py-0.5 rounded-full bg-stone text-inkMuted break-words">
                {activeSlide.source_citation}
              </span>
            )}
          </div>

          <p className="text-sm text-ink leading-relaxed max-w-[70ch] break-words">
            {activeSlide.explanation}
          </p>

          {activeSlide.mermaid_diagram.trim() && (
            <SafeMermaidDiagram chart={activeSlide.mermaid_diagram} />
          )}

          <div className="rounded-[14px] bg-[var(--cb-warn-soft)] px-4 py-3 text-xs text-[var(--cb-warn)] break-words">
            <strong className="font-semibold">Key takeaway: </strong>
            {activeSlide.key_takeaway}
          </div>
        </div>
      )}
    </div>
  );
}

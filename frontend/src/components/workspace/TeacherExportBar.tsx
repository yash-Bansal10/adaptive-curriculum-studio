"use client";

import { useEffect, useRef, useState } from "react";
import { ChevronDown, Download, Loader2 } from "lucide-react";
import { Segmented } from "@/components/ui/corbel-primitives";
import { ApiRequestError, apiDownloadText } from "@/lib/api-client";

interface TeacherExportBarProps {
  curriculumId: string;
  viewMode: "student" | "teacher";
  onToggleView: (mode: "student" | "teacher") => void;
  canViewTeacherControls: boolean;
}

export function TeacherExportBar({
  curriculumId,
  viewMode,
  onToggleView,
  canViewTeacherControls,
}: TeacherExportBarProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [downloading, setDownloading] = useState<"teacher" | "notebooklm" | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!menuOpen) return;

    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setMenuOpen(false);
    }
    function handlePointerDown(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handlePointerDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handlePointerDown);
    };
  }, [menuOpen]);

  async function handleExport(format: "teacher" | "notebooklm") {
    setMenuOpen(false);
    setExportError(null);
    setDownloading(format);
    try {
      const { text, filename } = await apiDownloadText(
        `/api/explainer/export/${curriculumId}?format=${format}`,
      );
      const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setExportError(
        err instanceof ApiRequestError
          ? err.message
          : "Export failed. Please retry in a moment.",
      );
    } finally {
      setDownloading(null);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      {canViewTeacherControls && (
        <Segmented
          small
          label="Workspace view mode"
          items={[
            { id: "student", label: "Student" },
            { id: "teacher", label: "Teacher Matrix" },
          ]}
          value={viewMode}
          onChange={(mode) => onToggleView(mode)}
        />
      )}

      <div ref={menuRef} className="relative">
        <button
          type="button"
          aria-expanded={menuOpen}
          aria-haspopup="menu"
          disabled={downloading !== null}
          onClick={() => setMenuOpen((o) => !o)}
          className="cb-btn h-8 px-3 text-xs"
        >
          {downloading ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin text-signal" strokeWidth={2} aria-hidden="true" />
          ) : (
            <Download className="w-3.5 h-3.5 text-signal" strokeWidth={1.75} aria-hidden="true" />
          )}
          <span>{downloading ? "Exporting..." : "Export"}</span>
          <ChevronDown className="w-3.5 h-3.5 text-inkMuted" strokeWidth={1.75} aria-hidden="true" />
        </button>

        {menuOpen && (
          <div
            role="menu"
            aria-label="Study pack exports"
            className="cb-float absolute right-0 mt-1.5 w-52 rounded-[18px] p-1.5 z-30"
          >
            {canViewTeacherControls && (
              <button
                type="button"
                role="menuitem"
                onClick={() => void handleExport("teacher")}
                className="w-full text-left px-3 py-2 rounded-[12px] text-xs font-semibold text-ink hover:bg-stone transition-colors"
              >
                Teacher Pack (.md)
              </button>
            )}
            <button
              type="button"
              role="menuitem"
              onClick={() => void handleExport("notebooklm")}
              className="w-full text-left px-3 py-2 rounded-[12px] text-xs font-semibold text-ink hover:bg-stone transition-colors"
            >
              NotebookLM Pack (.md)
            </button>
          </div>
        )}
      </div>

      {exportError && (
        <span
          role="alert"
          className="text-xs rounded-full px-3 py-1 bg-[var(--cb-down-soft)] text-[var(--cb-down)] font-medium"
        >
          {exportError}
        </span>
      )}
    </div>
  );
}

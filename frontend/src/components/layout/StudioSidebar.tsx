"use client";

import { useState } from "react";
import Link from "next/link";
import {
  Activity,
  ChevronDown,
  ClipboardCheck,
  FolderKanban,
  GitBranch,
  type LucideIcon,
  Network,
  Workflow,
} from "lucide-react";
import type { StreamStatus } from "@/hooks/use-studio-session";

export type SidebarSection = "setup" | "graph" | "assignment" | "logs" | "backend" | "agentic";

interface StudioSidebarProps {
  activeSection: SidebarSection;
  onSelectSection: (section: SidebarSection) => void;
  studioCurriculumId?: string | null;
  streamStatus?: StreamStatus;
}

export function StudioSidebar({
  activeSection,
  onSelectSection,
  studioCurriculumId,
  streamStatus,
}: StudioSidebarProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const hasCurriculum = Boolean(studioCurriculumId);

  const navItems: Array<{
    id: Exclude<SidebarSection, "setup">;
    label: string;
    group: "studio" | "exam";
    disabled: boolean;
    icon: LucideIcon;
  }> = [
    {
      id: "graph",
      label: "Visual Graph",
      group: "studio",
      disabled: !hasCurriculum,
      icon: GitBranch,
    },
    {
      id: "assignment",
      label: "Assignment",
      group: "studio",
      disabled: !hasCurriculum,
      icon: ClipboardCheck,
    },
    {
      id: "logs",
      label: "Execution Logs",
      group: "studio",
      disabled: !hasCurriculum,
      icon: Activity,
    },
    {
      id: "backend",
      label: "Backend",
      group: "exam",
      disabled: false,
      icon: Network,
    },
    {
      id: "agentic",
      label: "Agentic Flow",
      group: "exam",
      disabled: false,
      icon: Workflow,
    },
  ];

  function handleSelect(section: Exclude<SidebarSection, "setup">) {
    setMobileOpen(false);
    onSelectSection(section);
  }

  return (
    <aside
      aria-label="Primary Workspace Navigation"
      className="w-full lg:w-60 shrink-0 flex flex-col"
    >
      <div className="cb-pane p-2.5 lg:p-3 flex flex-col">
        <div className="lg:hidden px-2 py-1 flex items-center justify-between">
          <span className="font-mono text-xs uppercase tracking-wider text-inkMuted">
            Navigation
          </span>
          <button
            type="button"
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((o) => !o)}
            className="cb-btn h-8 px-3 text-xs"
          >
            <span>Menu</span>
            <ChevronDown
              className={`w-3.5 h-3.5 transition-transform ${mobileOpen ? "rotate-180" : ""}`}
              strokeWidth={1.75}
              aria-hidden={true}
            />
          </button>
        </div>

        <nav
          className={`${
            mobileOpen ? "flex mt-2 pt-2 border-t border-hairline" : "hidden"
          } lg:flex flex-col flex-1 gap-4`}
        >
          <div className="space-y-1">
            <div className="px-3 py-1 font-mono text-[11px] uppercase tracking-wider text-inkMuted">
              Courses
            </div>
            <Link
              href="/onboarding"
              onClick={() => {
                setMobileOpen(false);
                onSelectSection("setup");
              }}
              aria-current={activeSection === "setup" ? "page" : undefined}
              className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-full text-xs font-semibold transition-colors ${
                activeSection === "setup"
                  ? "bg-shell text-[var(--cb-on-pill)] shadow-[var(--cb-shadow-lift)]"
                  : "text-ink hover:bg-stone"
              }`}
            >
              <FolderKanban
                className={`w-4 h-4 shrink-0 ${
                  activeSection === "setup" ? "text-[var(--cb-on-pill)]" : "text-inkMuted"
                }`}
                strokeWidth={1.75}
                aria-hidden={true}
              />
              <span>Courses &amp; Setup</span>
            </Link>
          </div>

          <div className="space-y-1">
            <div className="px-3 py-1 font-mono text-[11px] uppercase tracking-wider text-inkMuted">
              Curriculum Studio
            </div>
            {navItems
              .filter((i) => i.group === "studio")
              .map((item) => {
                const Icon = item.icon;
                const isActive = activeSection === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    disabled={item.disabled}
                    onClick={() => handleSelect(item.id)}
                    aria-current={isActive ? "page" : undefined}
                    title={
                      item.disabled
                        ? "Index or open a course first to inspect this tab"
                        : item.label
                    }
                    className={`w-full flex items-center justify-between gap-2 px-3 py-2.5 rounded-full text-xs font-semibold transition-colors disabled:opacity-40 disabled:cursor-not-allowed ${
                      isActive
                        ? "bg-shell text-[var(--cb-on-pill)] shadow-[var(--cb-shadow-lift)]"
                        : "text-ink hover:bg-stone"
                    }`}
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <Icon
                        className={`w-4 h-4 shrink-0 ${
                          isActive ? "text-[var(--cb-on-pill)]" : "text-inkMuted"
                        }`}
                        strokeWidth={1.75}
                        aria-hidden={true}
                      />
                      <span className="truncate">{item.label}</span>
                    </span>
                    {item.id === "logs" && streamStatus === "live" && (
                      <span
                        className="w-2 h-2 rounded-full bg-emerald-500 shrink-0"
                        title="SSE stream live"
                        aria-label="Live telemetry active"
                      />
                    )}
                  </button>
                );
              })}
            {!hasCurriculum && (
              <p className="px-3 pt-1 text-xs text-inkMuted leading-snug">
                Create or select a course to unlock Graph, Assignment, and Logs.
              </p>
            )}
          </div>

          <div className="space-y-1 pt-3 border-t border-hairline">
            <div className="px-3 py-1 font-mono text-[11px] uppercase tracking-wider text-inkMuted">
              Architecture &amp; Viva
            </div>
            {navItems
              .filter((i) => i.group === "exam")
              .map((item) => {
                const Icon = item.icon;
                const isActive = activeSection === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleSelect(item.id)}
                    aria-current={isActive ? "page" : undefined}
                    className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-full text-xs font-semibold transition-colors ${
                      isActive
                        ? "bg-shell text-[var(--cb-on-pill)] shadow-[var(--cb-shadow-lift)]"
                        : "text-ink hover:bg-stone"
                    }`}
                  >
                    <Icon
                      className={`w-4 h-4 shrink-0 ${
                        isActive ? "text-[var(--cb-on-pill)]" : "text-inkMuted"
                      }`}
                      strokeWidth={1.75}
                      aria-hidden={true}
                    />
                    <span>{item.label}</span>
                  </button>
                );
              })}
          </div>
        </nav>
      </div>
    </aside>
  );
}

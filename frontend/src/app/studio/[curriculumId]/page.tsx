"use client";

import { use, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { AlertCircle, ArrowRight, BookOpenCheck } from "lucide-react";
import { AgenticFlowExplorer } from "@/components/agentic/AgenticFlowExplorer";
import { BackendFlowExplorer } from "@/components/backend/BackendFlowExplorer";
import { SkillTreeGraph } from "@/components/dag/SkillTreeGraph";
import { type SidebarSection, StudioSidebar } from "@/components/layout/StudioSidebar";
import { TopBar } from "@/components/layout/TopBar";
import {
  CORBEL_EXPO,
  CountUp,
  GlassPane,
  KpiTile,
  MiniBars,
  MiniRing,
  RiseTitle,
  Segmented,
} from "@/components/ui/corbel-primitives";
import { GlassBoxDrawer } from "@/components/telemetry/GlassBoxDrawer";
import { AssignmentRunner } from "@/components/workspace/AssignmentRunner";
import { NodeExplainerPanel } from "@/components/workspace/NodeExplainerPanel";
import { StudyReminderPanel } from "@/components/workspace/StudyReminderPanel";
import { TeacherExportBar } from "@/components/workspace/TeacherExportBar";
import { TeacherMatrixTable } from "@/components/workspace/TeacherMatrixTable";
import { useStudioSession } from "@/hooks/use-studio-session";
import type { WeeklyReminderResponseDTO } from "@/types/api";

type StudioTabSection = "graph" | "assignment" | "logs" | "backend" | "agentic";

export default function StudioPage({
  params,
}: {
  params: Promise<{ curriculumId: string }>;
}) {
  const { curriculumId } = use(params);
  const router = useRouter();
  const {
    authReady,
    user,
    detail,
    selectedNodeKey,
    setSelectedNodeKey,
    viewMode,
    setViewMode,
    events,
    metrics,
    streamStatus,
    streamError,
    reconnectStream,
    draftsByAssignment,
    setDraftForAssignment,
    resultsByAssignment,
    loading,
    error,
    handleAssignmentCreated,
    handleEvaluated,
  } = useStudioSession(curriculumId);

  const [sidebarSection, setSidebarSection] = useState<StudioTabSection>("graph");
  const [studyMode, setStudyMode] = useState<"assignment" | "explainer">("assignment");
  const [reminderPlan, setReminderPlan] = useState<WeeklyReminderResponseDTO | null>(null);

  useEffect(() => {
    const paramTab = new URLSearchParams(window.location.search).get("tab");
    if (
      paramTab === "graph" ||
      paramTab === "assignment" ||
      paramTab === "logs" ||
      paramTab === "backend" ||
      paramTab === "agentic"
    ) {
      setSidebarSection(paramTab);
    }
  }, []);

  const canViewTeacherControls = user?.role === "teacher";

  const selectedNode =
    detail?.dag.nodes.find((n) => n.node_key === selectedNodeKey) ?? detail?.dag.nodes[0] ?? null;

  const sortedNodes = detail
    ? [...detail.dag.nodes].sort((a, b) => a.order_index - b.order_index)
    : [];

  const nextUnlockedNodeKey =
    selectedNode
      ? (sortedNodes.find(
          (n) =>
            n.node_key !== selectedNode.node_key &&
            (n.status === "active" || n.status === "remedial"),
        )?.node_key ?? null)
      : null;

  const masteredCount = detail?.dag.nodes.filter((n) => n.status === "mastered").length ?? 0;
  const totalNodes = detail?.dag.nodes.length ?? 0;
  const openMisconceptions = detail?.misconceptions.filter((m) => !m.resolved).length ?? 0;
  const masteryRatio = totalNodes > 0 ? masteredCount / totalNodes : 0;

  function handleSidebarSelect(section: SidebarSection) {
    if (section === "setup") {
      router.push("/onboarding");
      return;
    }
    setSidebarSection(section);
  }

  if (!authReady) {
    return (
      <div className="min-h-screen flex flex-col">
        <div className="h-14 shrink-0" />
        <main
          className="flex-1 w-full max-w-[100rem] mx-auto px-4 sm:px-6 py-4"
          role="status"
          aria-busy="true"
          aria-label="Verifying session"
        >
          <h1 className="sr-only">Adaptive Curriculum Studio</h1>
          <div className="h-64 rounded-[22px] bg-stone animate-pulse" />
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      <TopBar
        user={user}
        showBackToCourses
        rightSlot={
          detail ? (
            <TeacherExportBar
              curriculumId={detail.dag.id}
              viewMode={viewMode}
              onToggleView={setViewMode}
              canViewTeacherControls={canViewTeacherControls}
            />
          ) : null
        }
      />

      <div className="flex-1 w-full max-w-[100rem] mx-auto px-4 sm:px-6 pb-8 pt-2 flex flex-col lg:flex-row gap-4 min-w-0">
        <StudioSidebar
          activeSection={sidebarSection}
          onSelectSection={handleSidebarSelect}
          studioCurriculumId={curriculumId}
          streamStatus={streamStatus}
        />

        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={sidebarSection}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6, transition: { duration: 0.15 } }}
            transition={{ duration: 0.35, ease: CORBEL_EXPO }}
            className="flex-1 min-w-0 flex flex-col"
          >
            {sidebarSection === "backend" ? (
              <main className="flex-1 min-w-0 flex flex-col">
                <BackendFlowExplorer />
              </main>
            ) : sidebarSection === "agentic" ? (
              <main className="flex-1 min-w-0 flex flex-col">
                <AgenticFlowExplorer
                  syllabusId={detail?.dag.syllabus_id ?? null}
                  defaultQuery={selectedNode?.title ?? detail?.dag.title ?? ""}
                  metrics={metrics}
                />
              </main>
            ) : loading ? (
              <main
                className="flex-1 min-w-0 space-y-4"
                role="status"
                aria-busy="true"
                aria-label="Loading curriculum studio"
              >
                <h1 className="sr-only">Loading Curriculum Studio</h1>
                <div className="h-80 rounded-[22px] bg-stone animate-pulse" />
                <div className="h-64 rounded-[22px] bg-stone animate-pulse" />
              </main>
            ) : error || !detail ? (
              <main className="flex-1 min-w-0 flex items-center justify-center p-6">
                <div
                  role="alert"
                  className="max-w-md w-full cb-float p-6 space-y-4 text-sm text-[var(--cb-down)]"
                >
                  <div className="flex items-start gap-3">
                    <AlertCircle
                      className="w-5 h-5 shrink-0 mt-0.5"
                      strokeWidth={1.75}
                      aria-hidden="true"
                    />
                    <div>
                      <h1 className="font-semibold text-ink">Unable to Open Curriculum</h1>
                      <p className="text-xs text-inkMuted mt-1">{error ?? "Curriculum not found."}</p>
                    </div>
                  </div>
                  <div>
                    <Link href="/onboarding" className="cb-btn h-9 px-4 text-xs">
                      Back to All Courses
                    </Link>
                  </div>
                </div>
              </main>
            ) : sidebarSection === "logs" ? (
              <main className="flex-1 min-w-0 flex flex-col">
                <GlassBoxDrawer
                  layout="full"
                  events={events}
                  metrics={metrics}
                  criticDiffs={detail.dag.critic_diffs}
                  streamStatus={streamStatus}
                  streamError={streamError}
                  onReconnect={reconnectStream}
                />
              </main>
            ) : sidebarSection === "graph" ? (
              <main className="flex-1 min-w-0 flex flex-col gap-4">
                <section aria-label="Course progress summary" className="grid grid-cols-2 xl:grid-cols-4 gap-3.5">
                  <KpiTile
                    tone="sky"
                    label="Course Mastery"
                    value={<CountUp value={masteryRatio * 100} format={(n) => `${Math.round(n)}%`} />}
                    sublabel={`${masteredCount} of ${totalNodes} modules`}
                    rightSlot={<MiniRing ratio={masteryRatio} />}
                    delay={0.02}
                  />
                  <KpiTile
                    tone="mint"
                    label="Baseline Diagnostic"
                    value={
                      <CountUp
                        value={detail.learner.diagnostic_score * 100}
                        format={(n) => `${Math.round(n)}%`}
                      />
                    }
                    sublabel={`Pace: ${detail.learner.learning_pace}`}
                    rightSlot={
                      <MiniBars
                        values={sortedNodes.slice(0, 4).map((n) => Math.max(0.2, n.mastery_score))}
                      />
                    }
                    delay={0.06}
                  />
                  <KpiTile
                    tone="lemon"
                    label="Critic Revisions"
                    value={<CountUp value={detail.dag.critic_diffs.length} />}
                    sublabel="Verified plan quality checks"
                    delay={0.1}
                  />
                  <KpiTile
                    tone="coral"
                    label="Open Focus Areas"
                    value={<CountUp value={openMisconceptions} />}
                    sublabel="Active misconceptions"
                    delay={0.14}
                  />
                </section>

                <GlassPane className="space-y-4" aria-label="Skill-Tree Curriculum Graph">
                  <div className="flex flex-wrap items-baseline justify-between gap-3">
                    <RiseTitle text={detail.dag.title} className="text-lg sm:text-xl" />
                    <span className="font-mono text-xs text-inkMuted tabular-nums">
                      Click any node to inspect or practice
                    </span>
                  </div>

                  <SkillTreeGraph
                    dag={detail.dag}
                    selectedNodeKey={selectedNode?.node_key ?? ""}
                    onSelectNode={setSelectedNodeKey}
                  />
                </GlassPane>

                {selectedNode && (
                  <GlassPane
                    delay={0.08}
                    className="flex flex-wrap items-center justify-between gap-4"
                    aria-label="Selected Module Overview"
                  >
                    <div className="min-w-0 space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2 text-xs font-mono text-inkMuted">
                        <span className="px-2.5 py-0.5 rounded-full bg-stone text-ink font-semibold">
                          {selectedNode.bloom_level}
                        </span>
                        <span className="capitalize">{selectedNode.status}</span>
                        <span>&middot; {Math.round(selectedNode.mastery_score * 100)}% mastery</span>
                      </div>
                      <h2 className="text-base font-semibold text-ink break-words">
                        {selectedNode.title}
                      </h2>
                      <p className="text-xs text-inkMuted max-w-prose break-words">
                        {selectedNode.description}
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() => {
                          setStudyMode("explainer");
                          setSidebarSection("assignment");
                        }}
                        className="cb-btn h-9 px-4 text-xs"
                      >
                        <BookOpenCheck className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
                        Watch Video / Slides
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setStudyMode("assignment");
                          setSidebarSection("assignment");
                        }}
                        className="cb-btn cb-btn-ink h-9 px-4 text-xs"
                      >
                        <span>Open Assignment</span>
                        <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
                      </button>
                    </div>
                  </GlassPane>
                )}

                {canViewTeacherControls && viewMode === "teacher" && (
                  <TeacherMatrixTable
                    nodes={detail.dag.nodes}
                    misconceptions={detail.misconceptions}
                    selectedNodeKey={selectedNode?.node_key ?? ""}
                    onSelectNode={(key) => {
                      setSelectedNodeKey(key);
                      setSidebarSection("assignment");
                    }}
                  />
                )}

                <StudyReminderPanel
                  curriculumId={detail.dag.id}
                  sessionId={detail.session_id}
                  plan={reminderPlan}
                  onPlanChange={setReminderPlan}
                  onPracticeNode={(key) => {
                    setSelectedNodeKey(key);
                    setStudyMode("assignment");
                    setSidebarSection("assignment");
                  }}
                />
              </main>
            ) : (
              <main className="flex-1 min-w-0 flex flex-col gap-4">
                <GlassPane className="p-4 space-y-2.5">
                  <div className="font-mono text-xs uppercase tracking-wider text-inkMuted">
                    Curriculum Modules
                  </div>
                  <div className="flex flex-wrap gap-1.5" role="group" aria-label="Select module">
                    {sortedNodes.map((n) => {
                      const isSel = n.node_key === selectedNode?.node_key;
                      return (
                        <button
                          key={n.node_key}
                          type="button"
                          aria-pressed={isSel}
                          onClick={() => setSelectedNodeKey(n.node_key)}
                          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold transition-all ${
                            isSel
                              ? "bg-shell text-[var(--cb-on-pill)] shadow-[var(--cb-shadow-lift)]"
                              : "bg-shellSurface text-ink shadow-[inset_0_0_0_1px_var(--cb-line)] hover:bg-surface"
                          }`}
                        >
                          <span className="truncate max-w-44">{n.title}</span>
                          <span className="font-mono text-xs opacity-75">
                            {Math.round(n.mastery_score * 100)}%
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </GlassPane>

                {selectedNode && (
                  <GlassPane className="space-y-5 flex-1" aria-label="Active Module Workspace">
                    <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-hairline">
                      <div className="min-w-0">
                        <RiseTitle text={selectedNode.title} className="text-lg sm:text-xl" />
                        <p className="text-xs text-inkMuted mt-1 max-w-prose break-words">
                          {selectedNode.description}
                        </p>
                      </div>

                      <Segmented
                        tabs
                        small
                        label="Module study modes"
                        items={[
                          { id: "assignment", label: "Assignment & Grader" },
                          { id: "explainer", label: "Video / Slide Explainer" },
                        ]}
                        value={studyMode}
                        onChange={setStudyMode}
                      />
                    </div>

                    {studyMode === "assignment" ? (
                      <div id="panel-assignment" role="tabpanel">
                        <AssignmentRunner
                          curriculumId={detail.dag.id}
                          sessionId={detail.session_id}
                          node={selectedNode}
                          assignments={detail.assignments}
                          misconceptions={detail.misconceptions}
                          draftsByAssignment={draftsByAssignment}
                          onDraftChange={setDraftForAssignment}
                          resultsByAssignment={resultsByAssignment}
                          hasNextUnlockedNode={nextUnlockedNodeKey}
                          onSelectNode={setSelectedNodeKey}
                          onAssignmentCreated={handleAssignmentCreated}
                          onEvaluated={handleEvaluated}
                        />
                      </div>
                    ) : (
                      <div id="panel-explainer" role="tabpanel">
                        <NodeExplainerPanel
                          curriculumId={detail.dag.id}
                          nodeKey={selectedNode.node_key}
                          sessionId={detail.session_id}
                        />
                      </div>
                    )}
                  </GlassPane>
                )}
              </main>
            )}
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}

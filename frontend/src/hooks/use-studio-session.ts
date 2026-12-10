"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiRequestError, apiRequest } from "@/lib/api-client";
import { getAccessToken, getStoredUser } from "@/lib/auth-storage";
import { subscribeTelemetryStream } from "@/lib/sse-client";
import type {
  AssignmentDTO,
  CurriculumDetailDTO,
  EvaluationResponseDTO,
  SessionMetricsDTO,
  TelemetryEventDTO,
  UserPublicDTO,
} from "@/types/api";

export type StreamStatus = "connecting" | "live" | "disconnected" | "error";

export function useStudioSession(curriculumId: string) {
  const router = useRouter();
  const [authReady, setAuthReady] = useState(false);
  const [user, setUser] = useState<UserPublicDTO | null>(null);
  const [detail, setDetail] = useState<CurriculumDetailDTO | null>(null);
  const [selectedNodeKey, setSelectedNodeKey] = useState<string>("");
  const [viewMode, setViewMode] = useState<"student" | "teacher">("student");

  const [events, setEvents] = useState<TelemetryEventDTO[]>([]);
  const [metrics, setMetrics] = useState<SessionMetricsDTO | null>(null);
  const [streamStatus, setStreamStatus] = useState<StreamStatus>("connecting");
  const [streamError, setStreamError] = useState<string | null>(null);

  const [draftsByAssignment, setDraftsByAssignment] = useState<Record<string, string>>({});
  const [resultsByAssignment, setResultsByAssignment] = useState<
    Record<string, EvaluationResponseDTO>
  >({});

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const sseUnsubRef = useRef<(() => void) | null>(null);

  const refreshMetrics = useCallback(async (sessionId: string) => {
    try {
      const m = await apiRequest<SessionMetricsDTO>(`/api/telemetry/metrics/${sessionId}`);
      setMetrics(m);
    } catch (err) {
      setStreamError(
        err instanceof ApiRequestError ? err.message : "Could not refresh telemetry metrics.",
      );
    }
  }, []);

  const connectStream = useCallback((sessionId: string) => {
    sseUnsubRef.current?.();
    setStreamStatus("connecting");
    setStreamError(null);
    sseUnsubRef.current = subscribeTelemetryStream(
      sessionId,
      (ev) => {
        setStreamStatus("live");
        setEvents((prev) => [...prev, ev]);
      },
      (err) => {
        setStreamStatus("error");
        setStreamError(err.message);
      },
      () => setStreamStatus("live"),
      () => setStreamStatus("disconnected"),
    );
  }, []);

  useEffect(() => {
    const token = getAccessToken();
    if (!token) {
      router.replace("/login");
      return;
    }

    const stored = getStoredUser();
    setUser(stored);
    setAuthReady(true);
    if (stored?.role === "teacher") {
      setViewMode("teacher");
    }

    let cancelled = false;

    apiRequest<CurriculumDetailDTO>(`/api/curriculum/${curriculumId}`)
      .then((data) => {
        if (cancelled) return;
        setDetail(data);
        const firstActive =
          data.dag.nodes.find((n) => n.status === "active" || n.status === "remedial") ??
          data.dag.nodes[0];
        if (firstActive) setSelectedNodeKey(firstActive.node_key);

        void refreshMetrics(data.session_id);
        connectStream(data.session_id);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(
          err instanceof ApiRequestError ? err.message : "Unable to load curriculum studio.",
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
      sseUnsubRef.current?.();
    };
  }, [connectStream, curriculumId, refreshMetrics, router]);

  const setDraftForAssignment = useCallback((assignmentId: string, text: string) => {
    setDraftsByAssignment((prev) => ({ ...prev, [assignmentId]: text }));
  }, []);

  const handleAssignmentCreated = useCallback(
    (asg: AssignmentDTO) => {
      setDetail((prev) =>
        prev ? { ...prev, assignments: [asg, ...prev.assignments] } : prev,
      );
      if (asg.starter_code) {
        setDraftsByAssignment((prev) => ({ ...prev, [asg.id]: asg.starter_code }));
      }
      if (detail) void refreshMetrics(detail.session_id);
    },
    [detail, refreshMetrics],
  );

  const handleEvaluated = useCallback(
    (assignmentId: string, res: EvaluationResponseDTO) => {
      setResultsByAssignment((prev) => ({ ...prev, [assignmentId]: res }));
      setDetail((prev) => {
        if (!prev) return prev;
        const nextAssignments = res.remedial_assignment
          ? [res.remedial_assignment, ...prev.assignments]
          : prev.assignments;
        const nextMisconceptions = res.diagnosed_misconception
          ? [res.diagnosed_misconception, ...prev.misconceptions]
          : prev.misconceptions;
        return {
          ...prev,
          dag: res.updated_dag,
          assignments: nextAssignments,
          misconceptions: nextMisconceptions,
        };
      });
      if (detail) void refreshMetrics(detail.session_id);
    },
    [detail, refreshMetrics],
  );

  return {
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
    reconnectStream: () => {
      if (detail) connectStream(detail.session_id);
    },
    draftsByAssignment,
    setDraftForAssignment,
    resultsByAssignment,
    loading,
    error,
    handleAssignmentCreated,
    handleEvaluated,
  };
}

import { API_BASE_URL } from "@/lib/api-client";
import { getAccessToken } from "@/lib/auth-storage";
import type { TelemetryEventDTO } from "@/types/api";

/**
 * Subscribe to live backend SSE telemetry using fetch() streaming so JWT stays in headers.
 */
export function subscribeTelemetryStream(
  sessionId: string,
  onEvent: (event: TelemetryEventDTO) => void,
  onError?: (err: Error) => void,
  onOpen?: () => void,
  onClose?: () => void,
): () => void {
  const controller = new AbortController();

  async function connect() {
    const token = getAccessToken();
    const headers: Record<string, string> = {};
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    try {
      const response = await fetch(`${API_BASE_URL}/api/telemetry/stream/${sessionId}`, {
        headers,
        signal: controller.signal,
      });

      if (!response.ok || !response.body) {
        throw new Error(`Telemetry stream failed (${response.status})`);
      }

      onOpen?.();

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (!controller.signal.aborted) {
        const { done, value } = await reader.read();
        if (done) {
          if (!controller.signal.aborted) onClose?.();
          break;
        }
        buffer += decoder.decode(value, { stream: true });

        const frames = buffer.split("\n\n");
        buffer = frames.pop() ?? "";

        for (const frame of frames) {
          for (const line of frame.split("\n")) {
            if (!line.startsWith("data:")) continue;
            const rawJson = line.slice(5).trim();
            if (!rawJson) continue;
            try {
              onEvent(JSON.parse(rawJson) as TelemetryEventDTO);
            } catch {
              // Ignore malformed heartbeat/partial frames
            }
          }
        }
      }
    } catch (err) {
      if (!controller.signal.aborted && onError && err instanceof Error) {
        onError(err);
      }
    }
  }

  void connect();
  return () => controller.abort();
}

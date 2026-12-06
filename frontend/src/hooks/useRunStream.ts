import { useEffect, useRef, useState } from "react";
import type { J } from "../types";

/** Live pipeline events via Server-Sent Events (real backend events, no simulation). */
export function useRunStream(runId: string | null) {
  const [events, setEvents] = useState<J[]>([]);
  const [stages, setStages] = useState<J[]>([]);
  const [done, setDone] = useState(false);
  const seen = useRef(new Set<number>());
  useEffect(() => {
    setEvents([]); setStages([]); setDone(false); seen.current = new Set();
    if (!runId) return;
    const es = new EventSource(`/api/pipeline/runs/${runId}/stream`);
    es.addEventListener("log", (m: MessageEvent) => {
      const e = JSON.parse(m.data);
      if (seen.current.has(e.id)) return;
      seen.current.add(e.id);
      setEvents((prev) => [...prev, e]);
    });
    es.addEventListener("stages", (m: MessageEvent) => setStages(JSON.parse(m.data)));
    es.addEventListener("done", () => { setDone(true); es.close(); });
    es.onerror = () => { /* browser auto-reconnects while the run is active */ };
    return () => es.close();
  }, [runId]);
  return { events, stages, done };
}

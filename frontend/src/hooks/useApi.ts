import { useCallback, useEffect, useRef, useState } from "react";

/** Fetch + optional polling. Keeps previous data while refreshing; exposes the real error. */
export function useApi<T>(fn: () => Promise<T>, deps: unknown[] = [], pollMs = 0) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const alive = useRef(true);
  const run = useCallback(async () => {
    try {
      const d = await fn();
      if (alive.current) { setData(d); setError(null); }
    } catch (e: any) {
      if (alive.current) setError(e?.message ?? String(e));
    } finally {
      if (alive.current) setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => {
    alive.current = true;
    setLoading(true);
    run();
    const t = pollMs ? setInterval(run, pollMs) : undefined;
    return () => { alive.current = false; if (t) clearInterval(t); };
  }, [run, pollMs]);
  return { data, error, loading, reload: run };
}

import { useSearchParams } from "react-router-dom";

/** The run shown across pages: ?run=<id>, else undefined (backend picks the latest finished run). */
export function useRunId(): [string | undefined, (id: string) => void] {
  const [sp, setSp] = useSearchParams();
  const run = sp.get("run") ?? undefined;
  return [run, (id: string) => { const n = new URLSearchParams(sp); n.set("run", id); setSp(n); }];
}

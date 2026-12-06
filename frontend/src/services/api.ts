import type { J } from "../types";

async function req(path: string, init?: RequestInit): Promise<J> {
  const r = await fetch(path, init);
  if (!r.ok) {
    let detail = r.statusText;
    try { detail = (await r.json()).detail ?? detail; } catch { /* ignore */ }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return r.json();
}

const q = (p: Record<string, string | number | undefined | null>) => {
  const s = Object.entries(p).filter(([, v]) => v !== undefined && v !== null && v !== "").map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`);
  return s.length ? "?" + s.join("&") : "";
};

export const api = {
  health: () => req("/api/health"),
  repositories: () => req("/api/repositories"),
  intelligence: (run?: string) => req(`/api/repositories/pallets/click/intelligence${q({ run_id: run })}`),
  symbols: (p: Record<string, string | number | undefined>) => req(`/api/repositories/pallets/click/symbols${q(p)}`),
  contracts: (p: Record<string, string | number | undefined>) => req(`/api/repositories/pallets/click/contracts${q(p)}`),
  source: (path: string, start: number, end: number) => req(`/api/repositories/pallets/click/source${q({ path, start, end })}`),
  startRun: (repository: string) => req("/api/pipeline/runs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ repository }) }),
  runs: () => req("/api/pipeline/runs"),
  run: (id: string) => req(`/api/pipeline/runs/${id}`),
  events: (id: string, after = 0, stage?: number) => req(`/api/pipeline/runs/${id}/events${q({ after, stage })}`),
  tasks: (run?: string) => req(`/api/tasks${q({ run_id: run })}`),
  task: (slug: string, run?: string) => req(`/api/tasks/${slug}${q({ run_id: run })}`),
  diversity: (run?: string) => req(`/api/tasks/diversity${q({ run_id: run })}`),
  certificates: (run?: string) => req(`/api/validation/certificates${q({ run_id: run })}`),
  summary: (run?: string) => req(`/api/validation/summary${q({ run_id: run })}`),
  exports: (run?: string) => req(`/api/exports${q({ run_id: run })}`),
  exportFile: (name: string, path: string) => req(`/api/exports/${name}/file${q({ path })}`),
  downloadUrl: (name: string) => `/api/exports/${name}/download`,
};

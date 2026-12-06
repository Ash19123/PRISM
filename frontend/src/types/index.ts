// The backend returns rich, loosely-typed JSON documents (persisted execution records).
// We keep them as `any` aliases on purpose: every field shown in the UI is read straight
// from those records, never synthesised on the client.
export type J = any;

export type Status = "passed" | "failed" | "not_run" | "running" | "succeeded" | "pending" | "skipped" | string;

export const CHECKS: { key: string; label: string; letter: string }[] = [
  { key: "provenance", label: "Provenance", letter: "A" },
  { key: "novelty", label: "Novelty", letter: "B" },
  { key: "baseline", label: "Baseline (nop)", letter: "C" },
  { key: "oracle", label: "Oracle", letter: "D" },
  { key: "regression", label: "Regression", letter: "—" },
  { key: "mutation", label: "Mutation", letter: "E" },
  { key: "diversity", label: "Diversity", letter: "F" },
];

import { useMemo, useState } from "react";
import clsx from "clsx";
import { Badge, Card, Empty, ErrorBox, PageHeader, Pill, RunPicker, Section, Tabs } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useRunId } from "../hooks/useRunId";
import { api } from "../services/api";
import type { J } from "../types";

const VERDICT_TONE: Record<string, string> = { duplicate: "bg-bad/25 text-rose-200 border-bad/50", similar: "bg-warn/15 text-amber-200 border-warn/40", distinct: "bg-ok/10 text-emerald-200 border-ok/30" };

function Heat({ slugs, values, verdicts, labels, onPick }: { slugs: string[]; values: number[][]; verdicts: (string | null)[][]; labels: Record<string, string>; onPick: (a: string, b: string) => void }) {
  return (
    <div className="overflow-x-auto"><table className="border-separate border-spacing-1 text-xs"><thead><tr><th />{slugs.map((s) => <th key={s} className="max-w-[88px] px-1 pb-1 align-bottom"><div className="mono -rotate-0 break-words text-[10px] font-medium leading-tight text-mute">{labels[s]}</div></th>)}</tr></thead>
      <tbody>{slugs.map((a, i) => <tr key={a}><td className="mono pr-2 text-right text-[10px] text-mute">{labels[a]}</td>
        {slugs.map((b, j) => { const v = values[i][j]; const verd = verdicts[i][j]; const self = i === j;
          return <td key={b}><button disabled={self} onClick={() => onPick(a, b)} title={`${a} × ${b}: ${v}`}
            className={clsx("flex h-11 w-[78px] items-center justify-center rounded-md border text-[11px] font-semibold tabular-nums transition hover:scale-105", self ? "border-line bg-ink-800 text-mute" : VERDICT_TONE[verd ?? "distinct"])}
            style={self ? {} : { opacity: 0.45 + Math.min(v, 1) * 0.55 }}>{self ? "—" : v.toFixed(2)}</button></td>; })}</tr>)}</tbody></table></div>
  );
}

export default function DiversityEngine() {
  const [runId, setRun] = useRunId();
  const d = useApi(() => api.diversity(runId), [runId], 8000);
  const runs = useApi(() => api.runs(), []);
  const [metric, setMetric] = useState<"symbol" | "text">("symbol");
  const [pair, setPair] = useState<[string, string] | null>(null);
  const data = d.data;
  const labels: Record<string, string> = useMemo(() => Object.fromEntries(Object.entries(data?.candidates ?? {}).map(([s, c]: [string, J]) => [s, c.task_id ?? s.replace(/-/g, " ").slice(0, 16)])), [data]);
  const accepted = (data?.accepted_order ?? []) as string[];
  const finalSlugs = (data?.matrix?.slugs ?? []).filter((s: string) => data.candidates[s].status === "accepted");
  const p = pair ? data.pairs.find((x: J) => (x.a === pair[0] && x.b === pair[1]) || (x.a === pair[1] && x.b === pair[0])) : null;
  const mat = data?.matrix;

  return (
    <div className="space-y-5">
      <PageHeader title="Diversity Engine" subtitle="Do the tasks introduce different behaviours? Candidates are compared on category, affected symbols, API surface, scenarios and interactions — text similarity is only a supporting signal."
        right={<RunPicker runs={runs.data?.runs ?? []} value={data?.run_id ?? ""} onChange={setRun} />} />
      <ErrorBox error={d.error} />
      {!data && !d.loading && !d.error && <Empty title="No diversity analysis yet" />}
      {data && (<>
        <div className="grid gap-4 lg:grid-cols-5">
          <Section className="lg:col-span-3" title="Diversity matrix" hint="Every candidate vs every candidate (including rejected). Cell colour = structured verdict; number = selected metric. Click a cell for the full comparison."
            right={<Tabs value={metric} onChange={(v) => setMetric(v as any)} tabs={[{ id: "symbol", label: "Symbol overlap" }, { id: "text", label: "Text similarity" }]} />}>
            <Heat slugs={mat.slugs} values={metric === "symbol" ? mat.symbol_jaccard : mat.text_similarity} verdicts={mat.verdicts} labels={Object.fromEntries(mat.slugs.map((s: string) => [s, s.replace(/^(option|group|choice|duration|config)-/, "$1·").slice(0, 14)]))} onPick={(a, b) => setPair([a, b])} />
            <div className="mt-3 flex flex-wrap gap-3 text-[11px] text-mute"><span className="flex items-center gap-1.5"><i className="h-3 w-3 rounded border border-ok/30 bg-ok/10" />distinct</span><span className="flex items-center gap-1.5"><i className="h-3 w-3 rounded border border-warn/40 bg-warn/15" />similar</span><span className="flex items-center gap-1.5"><i className="h-3 w-3 rounded border border-bad/50 bg-bad/25" />duplicate (rejected)</span></div>
          </Section>
          <Section className="lg:col-span-2" title={p ? `${p.a} × ${p.b}` : "Pair comparison"} right={p && <Badge status={p.verdict === "duplicate" ? "rejected" : p.verdict === "similar" ? "incomplete" : "passed"} label={p.verdict.toUpperCase()} />}>
            {p ? (<div className="space-y-2 text-sm">
              {[["Same behavioural category", p.same_category ? "yes" : "no"], ["Affected-symbol Jaccard", p.symbol_jaccard], ["API-surface Jaccard", p.api_jaccard], ["Test-scenario Jaccard", p.scenario_jaccard], ["Interaction Jaccard", p.interaction_jaccard], ["File Jaccard", p.file_jaccard], ["Text similarity (TF-IDF)", p.text_similarity]].map(([k, v]) => (
                <div key={k as string} className="flex justify-between border-b border-line/60 py-1 last:border-0"><span className="text-mute">{k}</span><span className="mono text-slate-100">{v as any}</span></div>))}
              {p.reasons.length > 0 && <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-rose-200">{p.reasons.map((r: string, i: number) => <li key={i}>{r}</li>)}</ul>}
              <p className="text-[11px] text-mute">Decision rule: duplicate if same category with ≥50% shared symbols or API surface, ≥75% shared symbols, or text similarity ≥ 0.60.</p>
            </div>) : <p className="py-10 text-center text-sm text-mute">Select a matrix cell.</p>}
          </Section>
        </div>

        <Section title="Decisions" hint="Greedy selection in priority order: a candidate is rejected if it duplicates one already accepted.">
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
            {(data.matrix.slugs as string[]).map((s) => { const dec = data.decisions[s]; const c = data.candidates[s];
              return (<div key={s} className={clsx("rounded-lg border p-3", dec.status === "rejected" ? "border-bad/30 bg-bad/5" : dec.status === "passed" ? "border-ok/25 bg-ok/5" : "border-line bg-ink-900/50")}>
                <div className="flex items-center justify-between"><span className="mono text-xs text-slate-200">{s}</span><Badge status={dec.status === "passed" ? "passed" : dec.status === "rejected" ? "rejected" : "skipped"} label={dec.status === "skipped" ? `SKIPPED · ${c.rejected_at_stage ? "stage " + c.rejected_at_stage : ""}` : dec.status.toUpperCase()} /></div>
                <div className="mt-1 text-xs text-mute">{c.category}</div>
                {dec.reasons.length > 0 && <p className="mt-2 text-xs text-slate-300">{dec.reasons[0]}</p>}
              </div>); })}
          </div>
        </Section>

        <Section title="Structured behavioural profiles of the accepted tasks" hint="What each accepted task changes — side by side.">
          <div className="overflow-x-auto"><table className="w-full min-w-[900px] text-xs"><thead className="h-label text-left"><tr><th className="w-32 pb-2">Dimension</th>{finalSlugs.map((s: string) => <th key={s} className="pb-2 pr-3"><span className="mono text-indigo-300">{labels[s]}</span><div className="font-normal normal-case tracking-normal text-slate-300">{data.candidates[s].title}</div></th>)}</tr></thead>
            <tbody>{([["Category", (p: J) => <Pill tone="violet">{p.category}</Pill>], ["API surface", (p: J) => <div className="space-y-1">{p.api_surface.map((a: string) => <div key={a} className="mono text-slate-200">{a}</div>)}</div>],
              ["Affected symbols", (p: J) => <div className="space-y-1">{p.symbols.map((a: string) => <div key={a} className="mono text-mute">{a.replace("click.", "")}</div>)}</div>],
              ["Feature interactions", (p: J) => <div className="flex flex-wrap gap-1">{p.interactions.map((a: string) => <Pill key={a}>{a}</Pill>)}</div>],
              ["Test scenarios", (p: J) => <div className="flex flex-wrap gap-1">{p.scenarios.map((a: string) => <Pill key={a}>{a}</Pill>)}</div>],
              ["Acceptance criteria", (p: J) => <span className="text-slate-200">{p.criteria.length}</span>]] as [string, (p: J) => any][]).map(([label, render]) => (
              <tr key={label} className="border-t border-line/60 align-top"><td className="py-2.5 pr-3 font-medium text-mute">{label}</td>{finalSlugs.map((s: string) => <td key={s} className="py-2.5 pr-3">{render(data.profiles[s])}</td>)}</tr>))}</tbody></table></div>
        </Section>
      </>)}
    </div>
  );
}

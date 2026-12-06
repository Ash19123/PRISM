import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Cell, Pie, PieChart, ResponsiveContainer } from "recharts";
import clsx from "clsx";
import { Download, Fingerprint, GitCommit, ShieldCheck, ShieldAlert, Copy, XCircle } from "lucide-react";
import { Badge, Card, Code, Empty, ErrorBox, KV, PageHeader, Pill, RunPicker, Section, StatusIcon } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useRunId } from "../hooks/useRunId";
import { api } from "../services/api";
import { CHECKS, type J } from "../types";

function Ring({ value, total, label, tone }: { value: number; total: number; label: string; tone: string }) {
  const data = [{ v: value }, { v: Math.max(total - value, 0) }];
  return (
    <div className="relative h-36 w-36">
      <ResponsiveContainer><PieChart><Pie data={data} dataKey="v" innerRadius={48} outerRadius={64} startAngle={90} endAngle={-270} stroke="none">
        <Cell fill={tone} /><Cell fill="#16204a" /></Pie></PieChart></ResponsiveContainer>
      <div className="absolute inset-0 flex flex-col items-center justify-center"><div className="text-2xl font-semibold text-white">{value}<span className="text-sm text-mute">/{total}</span></div><div className="text-[10px] uppercase tracking-widest text-mute">{label}</div></div>
    </div>
  );
}

function Letter({ l, status }: { l: string; status: string }) {
  return <span className={clsx("flex h-7 w-7 items-center justify-center rounded-md border text-xs font-bold",
    status === "passed" ? "border-ok/50 bg-ok/10 text-ok" : status === "failed" ? "border-bad/50 bg-bad/10 text-bad" : "border-line bg-ink-800 text-mute")}>{l}</span>;
}

export default function ProofLab() {
  const [runId, setRun] = useRunId();
  const [sp, setSp] = useSearchParams();
  const certs = useApi(() => api.certificates(runId), [runId], 8000);
  const tasks = useApi(() => api.tasks(runId).catch(() => null), [runId], 8000);
  const runs = useApi(() => api.runs(), []);
  const [showJson, setShowJson] = useState(false);
  const list: J[] = certs.data?.certificates ?? [];
  const sel = list.find((c) => c.task_id === sp.get("task")) ?? list[0];
  const certified = list.filter((c) => c.overall_status === "certified").length;
  const rejected: J[] = (tasks.data?.candidates ?? []).filter((c: J) => c.status === "rejected" && c.checks?.proof);
  const rejectedDetail = useApi(() => (rejected[0] ? api.task(rejected[0].slug, runId) : Promise.resolve(null)), [rejected[0]?.slug, runId]);

  const mutRows = useMemo(() => (sel?.mutation?.mutants ?? []) as J[], [sel]);
  const download = () => {
    const blob = new Blob([JSON.stringify(sel, null, 2)], { type: "application/json" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `${sel.task_id}.certificate.json`; a.click();
  };

  return (
    <div className="space-y-6">
      <PageHeader title="PRISM Proof Laboratory" subtitle="Every task carries a machine-verifiable Proof Certificate. Statuses are copied from recorded execution evidence; a check that has not run is NOT RUN, never passed."
        right={<RunPicker runs={runs.data?.runs ?? []} value={certs.data?.run_id ?? ""} onChange={setRun} />} />
      <ErrorBox error={certs.error} />
      {!list.length && !certs.loading && <Empty title="No certificates yet">Certificates are issued by stage 16 once tasks have passed Harbor validation. Start a generation run from the Command Center.</Empty>}

      {list.length > 0 && (<>
        <Card glow className="card-pad">
          <div className="flex flex-wrap items-center gap-8">
            <div className="flex items-center gap-4"><div className="rounded-2xl border border-violet-400/40 bg-violet-500/10 p-3 text-violet-300"><ShieldCheck size={34} /></div>
              <div><div className="text-3xl font-semibold text-white">{certified}<span className="text-xl text-mute"> / {list.length}</span></div><div className="text-sm text-mute">certified proof certificates</div></div></div>
            <div className="min-w-[520px] flex-1 overflow-x-auto">
              <table className="w-full text-xs"><thead><tr><th className="pb-2 text-left h-label">Check</th>{list.map((c) => <th key={c.task_id} className="pb-2 text-center"><button onClick={() => setSp({ ...(runId ? { run: runId } : {}), task: c.task_id })} className={clsx("mono rounded px-1.5 py-0.5", sel?.task_id === c.task_id ? "bg-indigo-500/25 text-white" : "text-indigo-300 hover:text-white")}>{c.task_id}</button></th>)}</tr></thead>
                <tbody>{CHECKS.map((ch) => <tr key={ch.key} className="border-t border-line/60"><td className="py-1.5 text-slate-300">{ch.label}</td>
                  {list.map((c) => { const st = c[ch.key].status; return <td key={c.task_id} className="text-center"><span className={clsx("inline-flex h-6 w-6 items-center justify-center rounded-md border", st === "passed" ? "border-ok/40 bg-ok/10 text-ok" : st === "failed" ? "border-bad/40 bg-bad/10 text-bad" : "border-line bg-ink-800 text-mute")}><StatusIcon status={st} size={13} /></span></td>; })}</tr>)}
                  <tr className="border-t border-line"><td className="py-2 font-semibold text-white">Overall</td>{list.map((c) => <td key={c.task_id} className="text-center"><Badge status={c.overall_status} /></td>)}</tr></tbody></table>
            </div>
          </div>
        </Card>

        {sel && (<>
          <Card className="card-pad">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div><div className="flex items-center gap-2"><span className="mono text-sm text-indigo-300">{sel.task_id}</span><Badge status={sel.overall_status} /></div>
                <h2 className="mt-1 text-xl font-semibold text-white">{sel.task_name}</h2>
                <div className="mt-2 flex flex-wrap gap-2 text-xs"><Pill tone="indigo"><GitCommit size={11} />{sel.base_commit.slice(0, 12)}</Pill><Pill>{sel.repository}</Pill><Pill>{sel.license}</Pill><Pill>Harbor {sel.harbor_version}</Pill></div></div>
              <div className="flex flex-col items-end gap-2">
                <div className="flex items-center gap-2 text-xs text-mute"><Fingerprint size={14} className={sel.seal_valid ? "text-ok" : "text-bad"} />seal {sel.seal_valid ? "verified" : "INVALID"} · sha256 <span className="mono text-slate-300">{sel.integrity_digest.value.slice(0, 16)}…</span></div>
                <div className="flex gap-2"><button className="btn-ghost" onClick={download}><Download size={14} />Certificate JSON</button><button className="btn-ghost" onClick={() => setShowJson((s) => !s)}>{showJson ? "Hide" : "View"} JSON</button></div>
              </div>
            </div>
            {sel.overall_status !== "certified" && <div className="mt-3 rounded-lg border border-warn/40 bg-warn/10 p-3 text-sm text-warn">Not certified: {sel.failure_reasons.join("; ")}</div>}
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Section title={<span className="flex items-center gap-3"><Letter l="A" status={sel.provenance.status} />Provenance verification</span>} right={<Badge status={sel.provenance.status} />}>
              <KV k="Repository URL" v={sel.repository_url} mono /><KV k="Baseline commit (full SHA)" v={sel.base_commit} mono />
              <KV k="HEAD matches pin (in container)" v={String(sel.provenance.git.head_matches_pin)} /><KV k="Working tree pristine" v={String(sel.provenance.git.worktree_clean)} />
              <KV k="Reference patch applies cleanly" v={String(sel.provenance.patch.problems?.length === 0)} />
              <div className="mt-3 h-label">Source files</div><div className="mt-1.5 flex flex-wrap gap-1.5">{sel.provenance.files.map((f: J) => <Pill key={f.path} tone={f.exists_at_baseline ? "indigo" : "bad"}>{f.path}</Pill>)}</div>
              <div className="mt-3 h-label">Relevant symbols (path:line @ baseline)</div>
              <div className="mt-1 space-y-1">{sel.provenance.symbols.map((s: J) => <div key={s.id} className="flex justify-between text-xs"><span className="mono text-slate-200">{s.id.replace("click.", "")}</span><span className="mono text-mute">{s.path}:{s.line}</span></div>)}</div>
            </Section>

            <Section title={<span className="flex items-center gap-3"><Letter l="B" status={sel.novelty.status} />Novelty verification</span>} right={<Badge status={sel.novelty.status} />}
              hint="Evidence-backed overlap analysis — not a mathematical proof of novelty.">
              <p className="text-sm text-slate-300">{sel.novelty.details.candidate_description}</p>
              <div className="mt-3 h-label">Evidence</div><ul className="mt-1 list-disc space-y-1 pl-5 text-xs text-slate-300">{sel.novelty.evidence.map((e: string, i: number) => <li key={i}>{e}</li>)}</ul>
              <div className="mt-3 h-label">Relevant existing APIs · similarity</div>
              <div className="mt-1 space-y-1">{(sel.novelty.details.existing_apis ?? []).map((a: J) => <div key={a.symbol} className="flex items-center gap-2 text-xs"><span className="mono flex-1 truncate text-slate-200">{a.symbol.replace("click.", "")}</span><div className="h-1.5 w-24 overflow-hidden rounded bg-ink-700"><div className="h-full bg-indigo-400" style={{ width: `${Math.min(a.score * 200, 100)}%` }} /></div><span className="w-10 text-right text-mute">{a.score}</span></div>)}</div>
            </Section>

            {(["baseline", "oracle"] as const).map((k) => {
              const h = sel[k]; const letter = k === "baseline" ? "C" : "D";
              return (
                <Section key={k} title={<span className="flex items-center gap-3"><Letter l={letter} status={h.status} />{k === "baseline" ? "Baseline verification (nop)" : "Oracle verification"}</span>} right={<Badge status={h.status} />}
                  hint={k === "baseline" ? "Feature tests must fail while existing regression tests pass." : "The reference implementation must make every feature and regression test pass."}>
                  <div className="flex items-center justify-between rounded-lg border border-line bg-ink-900/60 px-4 py-3"><span className="text-sm text-mute">Harbor reward</span>
                    <span className="text-2xl font-semibold tabular-nums text-white">{h.reward?.toFixed(1) ?? "—"}<span className="ml-2 text-sm text-mute">expected {h.expected_reward.toFixed(1)}</span></span></div>
                  <div className="mt-3 h-label">Command</div><Code maxH="5rem">{h.command ?? "NOT RUN"}</Code>
                  <GradingBlock evidenceDir={h.detail?.evidence_dir} grading={sel.__grading?.[k]} detail={h.detail} />
                </Section>);
            })}

            <Section title="Regression safety" right={<Badge status={sel.regression.status} />} hint="Existing repository tests that passed on the baseline must still pass after the oracle patch.">
              <KV k="Baseline passing (non-feature)" v={sel.regression.baseline_passing} /><KV k="Preserved with oracle patch (pass_to_pass)" v={sel.regression.oracle_passing} /><KV k="Regressions" v={sel.regression.regressions.length} />
              <KV k="fail_to_pass tests" v={sel.feature_tests.fail_to_pass} /><KV k="pass_to_pass tests" v={sel.feature_tests.pass_to_pass} />
            </Section>

            <Section title={<span className="flex items-center gap-3"><Letter l="F" status={sel.diversity.status} />Behavioural diversity</span>} right={<Badge status={sel.diversity.status} />}>
              {sel.diversity.evidence.length ? <ul className="space-y-1.5 text-xs text-slate-300">{sel.diversity.evidence.map((e: string, i: number) => <li key={i}>{e}</li>)}</ul> : <p className="text-sm text-mute">First task selected — compared against later candidates in the Diversity Engine.</p>}
              <p className="mt-3 text-[11px] text-mute">Text similarity is a supporting signal; the decision uses category, affected symbols and API surface.</p>
            </Section>
          </div>

          <Section title={<span className="flex items-center gap-3"><Letter l="E" status={sel.mutation.status} />Mutation testing</span>} right={<Badge status={sel.mutation.status} />}
            hint="Mutants are generated only inside the lines added by the reference patch and executed in Docker against the feature tests. Survivors are never hidden.">
            <div className="grid gap-6 md:grid-cols-[170px_1fr]">
              <div className="flex flex-col items-center"><Ring value={sel.mutation.killed} total={sel.mutation.total} label="killed" tone={sel.mutation.surviving.length ? "#fbbf24" : "#34d399"} />
                <div className="mt-2 text-xs text-mute">score {(sel.mutation.score * 100).toFixed(0)}% · threshold {(sel.mutation.threshold * 100).toFixed(0)}%</div></div>
              <div>
                {sel.mutation.surviving.length > 0 && <div className="mb-3 rounded-lg border border-warn/40 bg-warn/10 p-3"><div className="mb-2 flex items-center gap-2 text-sm font-semibold text-warn"><ShieldAlert size={15} />{sel.mutation.surviving.length} surviving mutation(s) — reported, not hidden</div>
                  {sel.mutation.surviving.map((m: J) => <div key={m.id} className="mt-2 text-xs text-amber-100/90"><span className="mono">{m.id}</span> {m.description}<div className="mono mt-0.5 text-mute">{m.file}:{m.line} · {m.code}</div></div>)}</div>}
                <div className="max-h-80 overflow-auto rounded-lg border border-line"><table className="w-full text-xs"><thead className="sticky top-0 bg-ink-900 text-left h-label"><tr><th className="px-3 py-2">ID</th><th>Operator</th><th>Description</th><th>Location</th><th>Result</th></tr></thead>
                  <tbody>{mutRows.map((m) => <tr key={m.id} className="border-t border-line/60 align-top"><td className="mono px-3 py-1.5 text-indigo-300">{m.id}</td><td className="text-violet-300">{m.operator}</td><td className="max-w-md pr-2 text-slate-300">{m.description}</td><td className="mono text-mute">{m.file?.split("/").pop()}:{m.line}</td>
                    <td><Badge status={m.detected ? "passed" : "failed"} label={m.detected ? "KILLED" : "SURVIVED"} /></td></tr>)}</tbody></table></div>
              </div>
            </div>
          </Section>

          {showJson && <Section title="G · Final Proof Certificate (machine-readable JSON)" right={<button className="btn-ghost" onClick={() => navigator.clipboard?.writeText(JSON.stringify(sel, null, 2))}><Copy size={14} />Copy</button>}>
            <Code maxH="36rem">{JSON.stringify(sel, null, 2)}</Code></Section>}
        </>)}

        {rejected.length > 0 && (
          <Section title="Rejected by proof validation" hint="Candidates that passed the static gates but failed the executed evidence checks. They never receive a certificate.">
            {rejected.map((r) => (
              <div key={r.slug} className="mb-3 rounded-lg border border-bad/30 bg-bad/5 p-4 last:mb-0">
                <div className="flex items-center gap-2"><XCircle size={16} className="text-bad" /><span className="font-semibold text-white">{r.title}</span><span className="mono text-xs text-mute">{r.slug}</span><span className="text-xs text-bad">stage {r.rejected_at_stage}</span></div>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-rose-100/90">{r.rejection_reasons.map((x: string, i: number) => <li key={i} className="break-words">{x}</li>)}</ul>
                {rejectedDetail.data?.candidate?.slug === r.slug && rejectedDetail.data.candidate.checks?.proof?.baseline && (
                  <div className="mt-2 text-xs text-mute">Baseline run: {rejectedDetail.data.candidate.checks.proof.baseline.feature_passed} of {rejectedDetail.data.candidate.checks.proof.feature_test_count} feature tests passed on the untouched baseline (a valid feature task needs all of them to fail).</div>)}
              </div>))}
          </Section>)}
      </>)}
    </div>
  );
}

function GradingBlock({ detail }: { evidenceDir?: string; grading?: J; detail?: J }) {
  const g = detail?.grading;
  if (!g) return <p className="mt-3 text-xs text-mute">Evidence: {detail?.evidence_dir ?? "—"}</p>;
  return (
    <div className="mt-3 space-y-1">
      <KV k="fail_to_pass passed" v={`${g.fail_to_pass.passed} / ${g.fail_to_pass.total}`} /><KV k="pass_to_pass passed" v={`${g.pass_to_pass.passed} / ${g.pass_to_pass.total}`} />
      <KV k="Docker/Harbor duration" v={`${detail.duration_s}s`} /><KV k="Evidence files" v={detail.evidence_dir} mono />
    </div>
  );
}

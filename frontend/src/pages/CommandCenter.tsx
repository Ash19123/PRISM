import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { AlertTriangle, Copy, Play, GitCommit, Cpu, Check } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, Card, ErrorBox, Logo, Section, Stat, fmtDateTime, fmtDur, short, Pill } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useRunId } from "../hooks/useRunId";
import { api } from "../services/api";
import type { J } from "../types";

export default function CommandCenter({ health }: { health: J }) {
  const nav = useNavigate();
  const [runId] = useRunId();
  const repos = useApi(() => api.repositories(), [], 20000);
  const summary = useApi(() => api.summary(runId), [runId], 4000);
  const runs = useApi(() => api.runs(), [], 4000);
  const tasks = useApi(() => api.tasks(runId).catch(() => null), [runId], 6000);
  const [starting, setStarting] = useState(false);
  const [startErr, setStartErr] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const repo = repos.data?.permitted?.[0];
  const active = runs.data?.active as string | null;
  const s = summary.data?.run ? summary.data : null;
  const cands: J[] = tasks.data?.candidates ?? [];
  const stages: J[] = s?.stages ?? [];

  async function start() {
    setStarting(true); setStartErr(null);
    try { const r = await api.startRun(repo.slug); nav(`/pipeline?run=${r.run_id}`); }
    catch (e: any) { setStartErr(e.message); } finally { setStarting(false); }
  }

  const durData = stages.filter((x) => x.duration_s != null).map((x) => ({ name: `${x.num}`, label: x.name, dur: Math.round(x.duration_s * 10) / 10, status: x.status }));
  const rej: Record<string, number> = {};
  cands.filter((c) => c.status === "rejected").forEach((c) => { const k = `Stage ${c.rejected_at_stage}`; rej[k] = (rej[k] ?? 0) + 1; });
  const funnel = [
    { name: "Proposed", n: cands.length, c: "#6366f1" },
    ...Object.entries(rej).sort().map(([k, n]) => ({ name: `Rejected · ${k}`, n, c: "#fb7185" })),
    { name: "Accepted", n: cands.filter((c) => c.status === "accepted").length, c: "#34d399" },
    { name: "Certified", n: s?.certified ?? 0, c: "#a78bfa" },
  ];
  const nCert = s?.certified ?? 0;

  return (
    <div className="space-y-6">
      <Card glow className="relative overflow-hidden p-7">
        <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-violet-600/20 blur-3xl" />
        <div className="relative flex flex-wrap items-start justify-between gap-8">
          <div className="max-w-2xl">
            <div className="flex items-center gap-4"><Logo size={52} />
              <div><h1 className="text-4xl font-semibold tracking-[0.22em] text-white">PRISM</h1>
                <p className="text-sm font-medium uppercase tracking-[0.24em] text-indigo-300">Generate. Challenge. Verify.</p></div></div>
            <p className="mt-5 text-[15px] leading-relaxed text-slate-300">
              The <b className="text-white">Proof-Carrying Coding Task Factory</b>. PRISM turns a pinned open-source commit into
              feature-development benchmark tasks and attaches a machine-verifiable <b className="text-violet-300">Proof Certificate</b> to each one:
              provenance, novelty, solvability, regression safety, test strength and behavioural diversity — or it rejects the task.
            </p>
          </div>
          <div className="w-full max-w-md space-y-3">
            <div className="h-label">Repository</div>
            <select className="w-full rounded-lg border border-line bg-ink-800 px-3 py-2.5 text-sm text-white outline-none focus:border-indigo-500" value={repo?.slug ?? ""} onChange={() => {}}>
              {(repos.data?.permitted ?? []).map((r: J) => <option key={r.slug} value={r.slug}>{r.slug} — permitted</option>)}
            </select>
            {repo && (
              <div className="rounded-lg border border-line bg-ink-900/70 p-3 text-xs">
                <div className="flex items-center justify-between"><span className="flex items-center gap-1.5 text-mute"><GitCommit size={13} />Pinned commit · {repo.pinned_ref}</span>
                  <button className="text-mute hover:text-white" onClick={() => { navigator.clipboard?.writeText(repo.pinned_sha); setCopied(true); setTimeout(() => setCopied(false), 1500); }}>
                    {copied ? <Check size={13} /> : <Copy size={13} />}</button></div>
                <div className="mono mt-1 break-all text-slate-200">{repo.pinned_sha}</div>
                <div className="mt-2 flex flex-wrap gap-2">
                  <Pill tone="indigo">{repo.license}</Pill><Pill>python</Pill>
                  <Pill tone={repo.local.cloned ? (repo.local.head_matches_pin && !repo.local.dirty ? "ok" : "bad") : "slate"}>
                    {repo.local.cloned ? (repo.local.head_matches_pin && !repo.local.dirty ? "local clone pristine @ pin" : "local clone differs from pin") : "not cloned yet"}</Pill>
                </div>
              </div>
            )}
            <button className="btn-primary w-full justify-center py-3 text-[15px]" disabled={starting || !!active || !repo} onClick={start}>
              <Play size={16} />{active ? "RUN IN PROGRESS…" : starting ? "STARTING…" : "START GENERATION"}
            </button>
            {active && <Link className="block text-center text-xs text-indigo-300 hover:underline" to={`/pipeline?run=${active}`}>Open live run {active} →</Link>}
            <ErrorBox error={startErr} />
          </div>
        </div>
      </Card>

      {health && (!health.llm.configured || !health.docker.available) && (
        <div className="space-y-2">
          {!health.docker.available && <div className="flex items-start gap-3 rounded-lg border border-bad/40 bg-bad/10 px-4 py-3 text-sm text-bad"><AlertTriangle size={17} className="mt-0.5 shrink-0" /><span><b>Docker is not available</b> — validation stages will fail rather than be skipped. {health.docker.info}</span></div>}
          {!health.llm.configured && <div className="flex items-start gap-3 rounded-lg border border-warn/40 bg-warn/10 px-4 py-3 text-sm text-warn"><Cpu size={17} className="mt-0.5 shrink-0" /><span><b>No LLM configured.</b> {health.llm.message} Nothing in this application is labelled LLM-generated unless a model actually produced it.</span></div>}
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
        <Stat label="Pipeline" value={<span className="text-xl">{active ? "RUNNING" : (s?.run?.status ?? "IDLE").toUpperCase()}</span>} sub={s?.run ? `${s.run.id}` : "no runs yet"} tone={active ? "indigo" : s?.run?.status === "completed" ? "ok" : "warn"} />
        <Stat label="Repository analysis" value={<span className="text-xl">{stages.find((x) => x.num === 4)?.status === "succeeded" ? "DONE" : stages.find((x) => x.num === 4)?.status?.toUpperCase() ?? "—"}</span>} sub={s?.baseline_suite ? `baseline: ${s.baseline_suite.passed} tests pass` : "stage 4"} tone="indigo" />
        <Stat label="Candidates generated" value={cands.length || "—"} sub="through the factory" />
        <Stat label="Accepted / Rejected" value={<span><span className="text-ok">{s?.accepted ?? 0}</span><span className="text-mute"> / </span><span className="text-bad">{s?.rejected ?? 0}</span></span>} sub="by deterministic gates" />
        <Stat label="Proof certificates" value={<span>{nCert}<span className="text-lg text-mute"> / {s?.certificates ?? 0}</span></span>} sub="certified / issued" tone={nCert >= 5 ? "ok" : "warn"} />
        <Stat label="Harbor validated" value={<span>{(s?.harbor ?? []).filter((h: J) => h.baseline_reward === 0 && h.oracle_reward === 1).length}<span className="text-lg text-mute"> / 5</span></span>} sub="nop 0.0 · oracle 1.0" tone="ok" />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Stage durations" hint="Wall-clock seconds recorded by the pipeline for the selected run.">
          {durData.length ? (
            <div className="h-64"><ResponsiveContainer><BarChart data={durData}>
              <CartesianGrid stroke="#1d2850" vertical={false} /><XAxis dataKey="name" stroke="#8a94bd" tickLine={false} fontSize={11} /><YAxis stroke="#8a94bd" tickLine={false} fontSize={11} />
              <Tooltip contentStyle={{ background: "#0b1228", border: "1px solid #1d2850", borderRadius: 8, fontSize: 12 }} formatter={(v: any, _n: any, p: any) => [`${v}s`, p.payload.label]} />
              <Bar dataKey="dur" radius={[4, 4, 0, 0]}>{durData.map((d, i) => <Cell key={i} fill={d.status === "failed" ? "#fb7185" : "#6366f1"} />)}</Bar>
            </BarChart></ResponsiveContainer></div>
          ) : <p className="py-10 text-center text-sm text-mute">No stage timings yet.</p>}
        </Section>
        <Section title="Candidate funnel" hint="How many proposals each gate removed (counts from persisted candidate records).">
          {cands.length ? (
            <div className="h-64"><ResponsiveContainer><BarChart data={funnel} layout="vertical" margin={{ left: 40 }}>
              <CartesianGrid stroke="#1d2850" horizontal={false} /><XAxis type="number" stroke="#8a94bd" fontSize={11} allowDecimals={false} /><YAxis type="category" dataKey="name" stroke="#8a94bd" fontSize={11} width={130} />
              <Tooltip contentStyle={{ background: "#0b1228", border: "1px solid #1d2850", borderRadius: 8, fontSize: 12 }} />
              <Bar dataKey="n" radius={[0, 4, 4, 0]}>{funnel.map((f, i) => <Cell key={i} fill={f.c} />)}</Bar>
            </BarChart></ResponsiveContainer></div>
          ) : <p className="py-10 text-center text-sm text-mute">No candidates yet — start a generation run.</p>}
        </Section>
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <Section className="lg:col-span-3" title="Harbor validation results" hint="`harbor run -a nop` must score 0.0 and `-a oracle` must score 1.0.">
          {(s?.harbor ?? []).length ? (
            <table className="w-full text-sm"><thead className="h-label text-left"><tr><th className="py-2">Task</th><th>Baseline (nop)</th><th>Oracle</th><th>Certificate</th></tr></thead>
              <tbody>{s.harbor.map((h: J) => (
                <tr key={h.task_id} className="border-t border-line/60"><td className="py-2.5"><span className="mono text-indigo-300">{h.task_id}</span> <span className="text-slate-300">{h.task_name.replace("prism/", "")}</span></td>
                  <td><Badge status={h.baseline_reward === 0 ? "passed" : "failed"} label={`reward ${h.baseline_reward?.toFixed(1)}`} /></td>
                  <td><Badge status={h.oracle_reward === 1 ? "passed" : "failed"} label={`reward ${h.oracle_reward?.toFixed(1)}`} /></td>
                  <td><Badge status={h.overall} /></td></tr>))}</tbody></table>
          ) : <p className="py-8 text-center text-sm text-mute">No Harbor results recorded yet.</p>}
        </Section>
        <Section className="lg:col-span-2" title="Recent pipeline runs" right={<span className="text-xs text-mute">{runs.data?.runs?.length ?? 0} total</span>}>
          <div className="space-y-2">
            {(runs.data?.runs ?? []).slice(0, 6).map((r: J) => (
              <Link key={r.id} to={`/pipeline?run=${r.id}`} className="block rounded-lg border border-line bg-ink-900/60 px-3 py-2 text-xs transition hover:border-indigo-500/60">
                <div className="flex items-center justify-between"><span className="mono text-slate-200">{r.id}</span><Badge status={r.status} /></div>
                <div className="mt-1 flex justify-between text-mute"><span>{fmtDateTime(r.started_at)}</span><span>{r.ended_at ? fmtDur(r.ended_at - r.started_at) : "running"}</span></div>
                {r.summary && <div className="mt-1 text-mute">certified {r.summary.certified}/{r.summary.required} · rejected {r.summary.rejected} · base {short(r.sha, 8)}</div>}
              </Link>))}
            {!(runs.data?.runs ?? []).length && <p className="py-6 text-center text-sm text-mute">No runs yet.</p>}
          </div>
        </Section>
      </div>
    </div>
  );
}

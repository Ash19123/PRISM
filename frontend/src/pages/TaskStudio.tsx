import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, FileDiff, FlaskConical, Layers, ShieldCheck, XOctagon } from "lucide-react";
import { Badge, Card, Code, Empty, ErrorBox, KV, PageHeader, Pill, RunPicker, Section, Tabs } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useRunId } from "../hooks/useRunId";
import { api } from "../services/api";
import type { J } from "../types";

const STAGE_NAMES: Record<number, string> = { 6: "Candidate generation gates", 7: "Novelty analysis", 8: "Diversity analysis", 9: "Reference implementation", 10: "Feature tests", 11: "Proof validation", 12: "Mutation testing", 13: "Harbor package", 14: "Harbor baseline", 15: "Harbor oracle" };

export default function TaskStudio() {
  const [runId, setRun] = useRunId();
  const list = useApi(() => api.tasks(runId), [runId], 8000);
  const runs = useApi(() => api.runs(), []);
  const [slug, setSlug] = useState<string | null>(null);
  const [tab, setTab] = useState("spec");
  const [testFile, setTestFile] = useState<string | null>(null);
  const cands: J[] = list.data?.candidates ?? [];
  useEffect(() => { if (!slug && cands.length) setSlug(cands[0].slug); }, [cands.length]);
  const detail = useApi(() => (slug ? api.task(slug, runId) : Promise.resolve(null)), [slug, runId]);
  const c: J | undefined = detail.data?.candidate;
  const rejected = c?.status === "rejected";

  return (
    <div className="space-y-5">
      <PageHeader title="Feature Task Studio" subtitle="Review every generated feature candidate — accepted tasks with their patch and tests, and rejected candidates with the exact gate and evidence that removed them."
        right={<RunPicker runs={runs.data?.runs ?? []} value={list.data?.run_id ?? ""} onChange={setRun} />} />
      <ErrorBox error={list.error} />
      {!cands.length && !list.loading && <Empty title="No candidates yet">Start a generation run from the Command Center.</Empty>}
      {cands.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-[310px_1fr]">
          <div className="space-y-2">
            <div className="flex gap-2 text-xs"><Pill tone="ok">{list.data.counts.accepted} accepted</Pill><Pill tone="bad">{list.data.counts.rejected} rejected</Pill><Pill>{list.data.counts.total} proposed</Pill></div>
            {cands.map((x) => (
              <button key={x.slug} onClick={() => { setSlug(x.slug); setTab("spec"); setTestFile(null); }}
                className={`w-full rounded-xl border p-3 text-left transition ${slug === x.slug ? "border-indigo-400 bg-indigo-500/10 shadow-glow" : "border-line bg-ink-850/70 hover:border-indigo-500/50"}`}>
                <div className="flex items-center justify-between gap-2"><span className="mono text-[11px] text-indigo-300">{x.task_id ?? x.slug}</span><Badge status={x.status} /></div>
                <div className="mt-1.5 text-sm font-medium leading-snug text-white">{x.title}</div>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px] text-mute"><Pill tone="violet">{x.category}</Pill>{x.status === "rejected" && <span className="text-bad">stage {x.rejected_at_stage}</span>}</div>
              </button>))}
          </div>
          <div className="min-w-0 space-y-4">
            {c && (<>
              <Card glow={!rejected} className="card-pad">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div><div className="flex items-center gap-2"><span className="mono text-xs text-indigo-300">{c.task_id ?? "—"}</span><span className="mono text-xs text-mute">{c.slug}</span></div>
                    <h2 className="mt-1 text-xl font-semibold text-white">{c.title}</h2></div>
                  <div className="flex flex-wrap items-center gap-2"><Badge status={c.status} /><Pill tone="violet">{c.category}</Pill><Pill>{c.change_type}</Pill>
                    <span title={c.source?.label}><Pill tone={c.source?.kind === "llm" ? "violet" : "indigo"}>{({ llm: "LLM-proposed", synth: "generated this run", control: "negative control" } as Record<string, string>)[c.source?.kind] ?? "stored bundle"}</Pill></span></div>
                </div>
                <p className="mt-3 text-sm text-slate-300"><b className="text-white">User problem · </b>{c.user_problem}</p>
              </Card>

              {rejected && (
                <Card className="border-bad/40 bg-bad/5 card-pad">
                  <div className="flex items-center gap-2 text-bad"><XOctagon size={18} /><h3 className="font-semibold">Rejected at stage {c.rejected_at_stage} — {STAGE_NAMES[c.rejected_at_stage] ?? ""}</h3></div>
                  <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm text-rose-100/90">{c.rejection_reasons.map((r: string, i: number) => <li key={i} className="break-words">{r}</li>)}</ul>
                  <p className="mt-3 text-xs text-mute">This candidate did not count towards the five accepted tasks. The reason above is the gate's real output, recorded in the run database.</p>
                </Card>)}

              <Tabs value={tab} onChange={setTab} tabs={[
                { id: "spec", label: "Specification" }, { id: "criteria", label: "Acceptance & edge cases" }, { id: "analysis", label: "Analysis & evidence" },
                { id: "patch", label: <span className="flex items-center gap-1.5"><FileDiff size={13} />Reference patch</span> },
                { id: "tests", label: <span className="flex items-center gap-1.5"><FlaskConical size={13} />Feature tests</span> },
                { id: "regression", label: "Regression tests" }, { id: "difficulty", label: "Difficulty & diversity" }]} />

              {tab === "spec" && <Section title="Task instruction for the evaluated agent" hint="What the independent coding agent receives. The reference solution and hidden tests are not part of it.">
                <div className="space-y-4 text-sm text-slate-300"><p><b className="text-white">Capability · </b>{c.capability}</p><div className="h-label">Specification</div>
                  <pre className="whitespace-pre-wrap rounded-lg border border-line bg-ink-950/80 p-4 font-sans text-[13.5px] leading-6 text-slate-200">{c.specification}</pre>
                  <div className="h-label">Expected behaviour</div><ul className="list-disc space-y-1 pl-5">{c.expected_behaviour.map((e: string) => <li key={e}>{e}</li>)}</ul></div></Section>}

              {tab === "criteria" && <div className="grid gap-4 md:grid-cols-2">
                <Section title="Acceptance criteria"><ul className="space-y-2">{c.acceptance_criteria.map((a: J) => (
                  <li key={a.id} className="flex gap-3 text-sm"><span className="mono shrink-0 text-indigo-300">{a.id}</span><span className="text-slate-300">{a.text}
                    {c.checks?.tests?.criteria_coverage?.[a.id] && <span className="ml-2 text-[11px] text-ok">· {c.checks.tests.criteria_coverage[a.id].length} test(s)</span>}</span></li>))}</ul></Section>
                <Section title="Edge cases"><ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-300">{c.edge_cases.map((e: string) => <li key={e}>{e}</li>)}</ul>
                  <div className="mt-4 h-label">Test scenario categories</div><div className="mt-2 flex flex-wrap gap-1.5">{c.test_scenarios.map((s: string) => <Pill key={s}>{s}</Pill>)}</div></Section></div>}

              {tab === "analysis" && <div className="grid gap-4 lg:grid-cols-2">
                <Section title="Existing behaviour analysis"><p className="text-sm text-slate-300">{c.existing_behaviour}</p>
                  <div className="mt-4 h-label">Affected files</div><div className="mt-1.5 flex flex-wrap gap-1.5">{c.affected_files.map((f: string) => <Pill key={f} tone="indigo">{f}</Pill>)}</div>
                  <div className="mt-4 h-label">Affected symbols (resolved at the baseline)</div>
                  <div className="mt-1.5 space-y-1">{(c.checks?.provenance?.symbols ?? []).map((s: J) => <div key={s.id} className="flex items-center justify-between text-xs"><span className="mono text-slate-200">{s.id.replace("click.", "")}</span><span className={s.found ? "text-mute" : "text-bad"}>{s.found ? `${s.path}:${s.line}` : "NOT FOUND"}</span></div>)}</div></Section>
                <Section title="Novelty evidence" right={c.checks?.novelty && <Badge status={c.checks.novelty.status} />}>
                  {c.checks?.novelty ? (<div className="space-y-3 text-sm">
                    <KV k="Concept terms" v={c.checks.novelty.concept_terms.join(" + ")} mono /><KV k="API collisions" v={c.checks.novelty.api_collisions.length} />
                    <KV k="Existing public-API statements" v={c.checks.novelty.source_overlap.length} /><KV k="Docs paragraphs (informational)" v={c.checks.novelty.docs_overlap_count} /><KV k="Existing tests (informational)" v={c.checks.novelty.test_overlap_count} />
                    <div className="h-label">Nearest existing APIs (TF-IDF)</div>
                    {c.checks.novelty.nearest_apis.map((n: J) => <div key={n.symbol} className="flex justify-between text-xs"><span className="mono text-slate-200">{n.symbol.replace("click.", "")}</span><span className="text-mute">{n.score}</span></div>)}
                    {c.checks.novelty.docs_overlap.slice(0, 2).map((d: J, i: number) => <p key={i} className="rounded-lg border border-line bg-ink-900/60 p-2 text-xs text-mute"><span className="mono text-indigo-300">{d.path}:{d.line}</span> {d.snippet}</p>)}
                    {c.checks.novelty.source_overlap.map((d: J, i: number) => <p key={i} className="rounded-lg border border-bad/30 bg-bad/5 p-2 text-xs text-rose-200"><span className="mono">{d.symbol}</span> {d.unit} — {d.snippet}</p>)}
                    {c.checks.proof && <div className="rounded-lg border border-ok/30 bg-ok/5 p-2 text-xs text-emerald-200">Behavioural check: {c.checks.proof.baseline.feature_failed}/{c.checks.proof.feature_test_count} feature tests fail on the untouched baseline.</div>}
                    <p className="text-[11px] text-mute">{c.checks.novelty.limits}</p></div>) : <p className="text-sm text-mute">Novelty analysis was not run for this candidate (rejected earlier).</p>}</Section></div>}

              {tab === "patch" && (c.patch ? <Section title="Reference implementation" hint="Never shown to the evaluated agent. Applied by the oracle (`solution/solve.sh`)."
                right={<Pill tone="ok">{c.checks.implementation.additions}+ / {c.checks.implementation.deletions}-</Pill>}><Code lang="diff" maxH="36rem">{c.patch}</Code>
                <div className="mt-3 text-xs text-mute">Origin: {c.checks.implementation.origin?.label}</div></Section> : <Empty title="No reference patch">This candidate was rejected before an implementation was validated.</Empty>)}

              {tab === "tests" && (c.tests && Object.keys(c.tests).length ? (() => { const files = Object.keys(c.tests); const f = testFile ?? files[0]; return (
                <Section title="Independent feature tests" hint="Derived from the specification's acceptance criteria. Each is tagged AC-n."><div className="mb-3 flex flex-wrap gap-2">{files.map((n) => <button key={n} onClick={() => setTestFile(n)} className={`chip ${n === f ? "border-indigo-400 text-indigo-200" : "border-line text-mute"}`}>{n}</button>)}</div>
                  <div className="mb-3 grid gap-1">{(c.checks.tests?.tests ?? []).map((t: J) => <div key={t.name} className="flex items-center justify-between text-xs"><span className="mono text-slate-200">{t.name}</span><span className="text-mute">{t.criteria.join(", ") || "—"} · {t.assertions} asserts</span></div>)}</div>
                  <Code maxH="30rem">{c.tests[f]}</Code></Section>); })() : <Empty title="No feature tests recorded" />)}

              {tab === "regression" && <Section title="Regression test references" hint="Existing repository tests that must still pass with the reference patch applied (pass_to_pass).">
                {c.checks?.proof ? (<div className="space-y-3 text-sm"><div className="grid gap-4 md:grid-cols-3"><KV k="pass_to_pass" v={c.checks.proof.pass_to_pass.length} /><KV k="fail_to_pass" v={c.checks.proof.fail_to_pass.length} /><KV k="regressions found" v={c.checks.proof.regressions.length} /></div>
                  <div className="h-label">fail_to_pass (feature tests)</div><Code maxH="12rem">{c.checks.proof.fail_to_pass.join("\n")}</Code>
                  <div className="h-label">pass_to_pass (first 40 of {c.checks.proof.pass_to_pass.length})</div><Code maxH="14rem">{c.checks.proof.pass_to_pass.slice(0, 40).join("\n")}</Code></div>) : <p className="text-sm text-mute">Proof validation did not run for this candidate.</p>}</Section>}

              {tab === "difficulty" && <div className="grid gap-4 lg:grid-cols-2">
                <Section title="Difficulty indicators" hint="Measured from the validated artefacts; 'estimated' is the author's label.">
                  <KV k="Author's estimate" v={c.difficulty?.estimated} /><KV k="Source files touched" v={c.checks?.implementation?.files?.length ?? "—"} /><KV k="Patch size" v={c.checks?.implementation ? `+${c.checks.implementation.additions} / -${c.checks.implementation.deletions}` : "—"} />
                  <KV k="Acceptance criteria" v={c.acceptance_criteria.length} /><KV k="Feature tests" v={c.checks?.tests?.test_function_count ?? "—"} /><KV k="Assertions" v={c.checks?.tests?.assertion_count ?? "—"} /><KV k="Mutants generated / killed" v={c.checks?.mutation?.total ? `${c.checks.mutation.total} / ${c.checks.mutation.killed}` : "—"} /></Section>
                <Section title="Diversity comparison" hint="Structured behavioural comparison against previously accepted candidates.">
                  {(c.checks?.diversity?.evidence ?? []).length ? <ul className="space-y-1.5 text-xs text-slate-300">{c.checks.diversity.evidence.map((e: string, i: number) => <li key={i}>{e}</li>)}</ul> : <p className="text-sm text-mute">{c.checks?.diversity ? "First accepted candidate — nothing to compare against yet." : "Not evaluated."}</p>}
                  <Link to="/diversity" className="mt-3 inline-flex items-center gap-1 text-xs text-indigo-300 hover:underline">Open Diversity Engine <ArrowRight size={12} /></Link></Section></div>}

              {c.certificate && <Link to={`/proof?task=${c.task_id}`} className="btn-ghost w-full justify-center"><ShieldCheck size={16} />Open Proof Certificate {c.task_id} — {c.certificate.overall_status.toUpperCase()}</Link>}
            </>)}
          </div>
        </div>)}
    </div>
  );
}

import { useEffect, useMemo, useState } from "react";
import { Search, FileCode2, Folder, FileText, Network, Cpu, Eye } from "lucide-react";
import { Badge, Card, Code, ErrorBox, KV, PageHeader, Pill, Section, Stat, Tabs } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useRunId } from "../hooks/useRunId";
import { api } from "../services/api";
import type { J } from "../types";

function Tree({ nodes, depth = 0 }: { nodes: J[]; depth?: number }) {
  return (
    <ul className={depth ? "ml-4 border-l border-line pl-3" : ""}>
      {nodes.map((n) => (
        <li key={n.name + depth} className="py-0.5 text-[13px]">
          <span className="inline-flex items-center gap-1.5 text-slate-300">
            {n.type === "dir" ? <Folder size={13} className="text-indigo-300" /> : <FileText size={13} className="text-mute" />}{n.name}
            {n.type === "dir" && <span className="text-[11px] text-mute">{n.files} files</span>}
          </span>
          {n.children && <Tree nodes={n.children} depth={depth + 1} />}
        </li>
      ))}
    </ul>
  );
}

export default function RepoIntelligence({ health }: { health: J }) {
  const [runId] = useRunId();
  const intel = useApi(() => api.intelligence(runId), [runId]);
  const [tab, setTab] = useState("overview");
  const [mod, setMod] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [kind, setKind] = useState("");
  const [symSel, setSymSel] = useState<J | null>(null);
  const [snippet, setSnippet] = useState<J | null>(null);
  const syms = useApi(() => api.symbols({ q, kind, module: mod ?? undefined, limit: 120, run_id: runId }), [q, kind, mod, runId]);
  const d = intel.data;

  useEffect(() => {
    if (!symSel) { setSnippet(null); return; }
    api.source(symSel.path, symSel.line, Math.min(symSel.end_line, symSel.line + 70)).then(setSnippet).catch(() => setSnippet(null));
  }, [symSel]);

  const sorted = useMemo(() => [...(d?.modules ?? [])].sort((a: J, b: J) => b.loc - a.loc), [d]);
  const o = d?.overview;

  return (
    <div className="space-y-5">
      <PageHeader title="Repository Intelligence" subtitle="Structure extracted with the Python AST from the pinned baseline commit. Facts are labelled observed; model interpretations (if any) are kept separate."
        right={d && <Badge status="observed" label={`OBSERVED · ${d.source}`} />} />
      <ErrorBox error={intel.error} />
      {o && (<>
        <Card className="card-pad">
          <div className="grid gap-x-8 gap-y-1 md:grid-cols-2">
            <KV k="Repository" v={o.repository} mono /><KV k="Baseline commit" v={o.sha} mono /><KV k="Release tag" v={o.ref} /><KV k="License" v={o.license} />
          </div>
        </Card>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4 lg:grid-cols-8">
          {[["Modules", o.python_modules], ["Classes", o.classes], ["Functions", o.functions], ["Methods", o.methods], ["Public API", o.public_api_names], ["Test files", o.test_files], ["Test funcs", o.test_functions], ["Source LOC", o.source_loc.toLocaleString()]]
            .map(([l, v]) => <Stat key={l as string} label={l as string} value={v} />)}
        </div>
        <Tabs value={tab} onChange={setTab} tabs={[{ id: "overview", label: "Overview" }, { id: "modules", label: "Module explorer" }, { id: "symbols", label: "Symbol explorer" }, { id: "extension", label: "Extension points" }, { id: "tests", label: "Tests & docs" }, { id: "deps", label: "Dependencies" }, { id: "interp", label: "Interpretation (LLM)" }]} />

        {tab === "overview" && <div className="grid gap-4 lg:grid-cols-2">
          <Section title="Directory structure" hint="First two levels of the baseline checkout."><div className="max-h-[28rem] overflow-auto"><Tree nodes={d.directory} /></div></Section>
          <Section title="Public API surface" hint={`${d.public_api.length} names re-exported by click/__init__.py`}>
            <div className="flex max-h-[28rem] flex-wrap gap-1.5 overflow-auto">{d.public_api.map((n: string) => <Pill key={n} tone="indigo">{n}</Pill>)}</div>
          </Section></div>}

        {tab === "modules" && <div className="grid gap-4 lg:grid-cols-5">
          <Section className="lg:col-span-2" title="Python modules"><div className="space-y-1.5">
            {sorted.map((m: J) => (
              <button key={m.module} onClick={() => { setMod(m.module); setTab("symbols"); }} className="flex w-full items-center justify-between rounded-lg border border-line bg-ink-900/50 px-3 py-2 text-left text-sm transition hover:border-indigo-500/60">
                <span className="flex items-center gap-2 text-slate-200"><FileCode2 size={14} className="text-indigo-300" />{m.module}</span>
                <span className="text-xs text-mute">{m.loc} LOC · {m.classes.length} cls · {m.functions.length} fn</span></button>))}
          </div></Section>
          <Section className="lg:col-span-3" title="Module detail (click a module to jump to its symbols)" hint="Imports and public classes/functions as parsed from the AST.">
            <div className="space-y-4">{sorted.slice(0, 6).map((m: J) => (
              <div key={m.module} className="rounded-lg border border-line bg-ink-900/50 p-3">
                <div className="flex items-center justify-between"><span className="mono text-indigo-300">{m.path}</span><span className="text-xs text-mute">{m.loc} LOC</span></div>
                <p className="mt-1 text-xs text-mute">{m.doc_summary || "—"}</p>
                <div className="mt-2 flex flex-wrap gap-1">{m.classes.slice(0, 14).map((c: string) => <Pill key={c} tone="violet">{c}</Pill>)}</div>
                <div className="mt-1.5 text-[11px] text-mute">imports: {m.imports.join(", ")}</div></div>))}</div>
          </Section></div>}

        {tab === "symbols" && <div className="grid gap-4 lg:grid-cols-5">
          <Section className="lg:col-span-2" title="Symbols" right={mod && <button className="chip border-line text-mute hover:text-white" onClick={() => setMod(null)}>module: {mod} ✕</button>}>
            <div className="mb-3 flex gap-2"><div className="relative flex-1"><Search size={14} className="absolute left-3 top-2.5 text-mute" />
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search symbol or docstring…" className="w-full rounded-lg border border-line bg-ink-900 py-2 pl-9 pr-3 text-sm outline-none focus:border-indigo-500" /></div>
              <select value={kind} onChange={(e) => setKind(e.target.value)} className="rounded-lg border border-line bg-ink-900 px-2 text-sm"><option value="">all</option><option>class</option><option>function</option><option>method</option></select></div>
            <div className="max-h-[32rem] space-y-1 overflow-auto pr-1">
              {(syms.data?.symbols ?? []).map((s: J) => (
                <button key={s.id} onClick={() => setSymSel(s)} className={`w-full rounded-lg border px-3 py-1.5 text-left transition ${symSel?.id === s.id ? "border-indigo-400 bg-indigo-500/10" : "border-line bg-ink-900/50 hover:border-indigo-500/50"}`}>
                  <div className="flex items-center justify-between"><span className="mono truncate text-slate-100">{s.id.replace("click.", "")}</span><span className="chip border-line text-mute">{s.kind}</span></div>
                  <div className="truncate text-[11px] text-mute">{s.path}:{s.line}</div></button>))}
              {syms.data && !syms.data.symbols.length && <p className="py-6 text-center text-sm text-mute">No symbols match.</p>}
            </div>
          </Section>
          <Section className="lg:col-span-3" title={symSel ? symSel.id : "Symbol detail"} right={symSel && <Badge status="observed" />}>
            {symSel ? (<div className="space-y-3">
              <KV k="Provenance" v={`${symSel.path}:${symSel.line}-${symSel.end_line}`} mono /><KV k="Kind" v={symSel.kind} /><KV k="Exported by click" v={symSel.exported ? "yes" : "no"} />
              <KV k="Signature" v={`${symSel.name}${symSel.signature}`} mono />
              {symSel.params?.length > 0 && <KV k="Parameters" v={symSel.params.join(", ")} mono />}
              {symSel.raises?.length > 0 && <KV k="Raises" v={symSel.raises.join(", ")} mono />}
              <p className="text-sm text-slate-300">{symSel.doc_summary || "No docstring."}</p>
              {snippet && <><div className="h-label">Source @ pinned commit</div><Code>{snippet.code}</Code></>}
            </div>) : <p className="py-10 text-center text-sm text-mute">Select a symbol to see its signature, provenance and source snippet.</p>}
          </Section></div>}

        {tab === "extension" && <Section title={`Extension points (${d.extension_points.length})`} hint="Hooks, decorator factories and base classes where new capabilities attach. Derived from naming patterns and docstrings — observed, not guessed.">
          <div className="mb-3 flex flex-wrap gap-2">{Object.entries(d.extension_point_kinds).map(([k, n]) => <Pill key={k} tone="violet">{k}: {n as number}</Pill>)}</div>
          <div className="max-h-[32rem] overflow-auto"><table className="w-full text-sm"><thead className="h-label text-left"><tr><th className="py-2">Symbol</th><th>Kind</th><th>Where</th><th>Rationale</th></tr></thead>
            <tbody>{d.extension_points.slice(0, 200).map((p: J) => <tr key={p.symbol} className="border-t border-line/60 align-top"><td className="mono py-2 text-slate-100">{p.symbol.replace("click.", "")}</td><td><Pill tone="indigo">{p.kind}</Pill></td><td className="mono text-xs text-mute">{p.path}:{p.line}</td><td className="text-xs text-mute">{p.rationale[0]}</td></tr>)}</tbody></table></div>
        </Section>}

        {tab === "tests" && <div className="grid gap-4 lg:grid-cols-2">
          <Section title="Existing tests" hint={d.tests.coverage_note}><div className="mb-2 text-sm text-slate-300">{d.tests.total_test_functions} test functions in {d.tests.file_count} files</div>
            <div className="max-h-[26rem] overflow-auto"><table className="w-full text-sm"><tbody>{d.tests.files.map((f: J) => <tr key={f.path} className="border-t border-line/60"><td className="mono py-1.5 text-slate-200">{f.path.replace("tests/", "")}</td><td className="text-right text-mute">{f.test_functions} tests</td><td className="pl-3 text-right text-mute">{f.referenced_symbols.length} symbols</td></tr>)}</tbody></table></div></Section>
          <Section title="Documentation" hint={`${d.docs.length} Markdown files at the pinned commit`}><div className="max-h-[26rem] space-y-2 overflow-auto">{d.docs.map((x: J) => <div key={x.path} className="rounded-lg border border-line bg-ink-900/50 px-3 py-2"><div className="mono text-xs text-indigo-300">{x.path}</div><div className="text-sm text-slate-200">{x.title}</div></div>)}</div></Section></div>}

        {tab === "deps" && <div className="grid gap-4 lg:grid-cols-2">
          <Section title="Dependency information"><KV k="Requires Python" v={d.dependencies.requires_python} mono /><KV k="Runtime dependencies" v={d.dependencies.runtime_dependencies.length ? d.dependencies.runtime_dependencies.join(", ") : "none (stdlib only)"} />
            <KV k="Version" v={d.dependencies.version} /><KV k="Third-party imports" v={d.dependencies.third_party_imports.join(", ") || "none"} mono /></Section>
          <Section title="Dependency groups (test tooling)">{Object.entries(d.dependencies.dependency_groups).map(([g, v]) => <KV key={g} k={g} v={(v as string[]).join(", ")} />)}</Section>
          <Section className="lg:col-span-2" title="Standard-library imports used by the package"><div className="flex flex-wrap gap-1.5">{d.dependencies.stdlib_imports.map((i: string) => <Pill key={i}>{i}</Pill>)}</div></Section></div>}

        {tab === "interp" && <Section title="Facts vs interpretation" hint="Model-generated interpretations are never mixed with AST facts.">
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-lg border border-sky-400/30 bg-sky-500/5 p-4"><div className="mb-2 flex items-center gap-2 text-sm font-semibold text-sky-300"><Eye size={15} />Observed facts</div><p className="text-sm text-slate-300">Every symbol, signature, docstring, call-site, test reference and dependency on this page was extracted deterministically from the pinned commit and carries its source path and line number.</p></div>
            <div className="rounded-lg border border-violet-400/30 bg-violet-500/5 p-4"><div className="mb-2 flex items-center gap-2 text-sm font-semibold text-violet-300"><Cpu size={15} />LLM interpretations</div>
              <p className="text-sm text-slate-300">{health?.llm?.configured ? "An LLM is configured, but this run stored no interpretation documents." : health?.llm?.message ?? "Loading…"}</p>
              <p className="mt-2 text-xs text-mute">None are shown because none exist: the recorded run called no language model. Candidates were assembled by operator templates and judged by deterministic checks.</p></div>
          </div></Section>}
      </>)}
    </div>
  );
}

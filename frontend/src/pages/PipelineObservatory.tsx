import { useEffect, useMemo, useState } from "react";
import { Background, Controls, Handle, MarkerType, Position, ReactFlow, type Edge, type Node, type NodeProps } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import clsx from "clsx";
import { Badge, Card, ErrorBox, KV, PageHeader, RunPicker, StatusIcon, fmtDur, fmtTime } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useRunId } from "../hooks/useRunId";
import { useRunStream } from "../hooks/useRunStream";
import { api } from "../services/api";
import type { J } from "../types";

const RING: Record<string, string> = {
  succeeded: "border-ok/60 shadow-[0_0_24px_-8px_rgba(52,211,153,.7)]", failed: "border-bad/70 shadow-[0_0_24px_-6px_rgba(251,113,133,.8)]",
  running: "border-indigo-400 shadow-[0_0_28px_-4px_rgba(129,140,248,.9)]", pending: "border-line", skipped: "border-line opacity-60",
};

function StageNode({ data }: NodeProps) {
  const d = data as J;
  return (
    <div className={clsx("w-[158px] cursor-pointer rounded-xl border bg-ink-850 px-3 py-2.5 transition hover:brightness-125", RING[d.status] ?? "border-line", d.selected && "ring-2 ring-violet-400")}>
      <Handle type="target" position={Position.Left} className="!h-1.5 !w-1.5 !border-0 !bg-indigo-400" />
      <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-widest text-mute"><span>Stage {d.num}</span>
        <span className={clsx(d.status === "succeeded" && "text-ok", d.status === "failed" && "text-bad", d.status === "running" && "text-indigo-300")}><StatusIcon status={d.status} size={13} /></span></div>
      <div className="mt-1 text-[12.5px] font-semibold leading-snug text-white">{d.name}</div>
      <div className="mt-1 text-[11px] text-mute">{d.duration_s != null ? fmtDur(d.duration_s) : d.status === "running" ? "running…" : "—"}</div>
      <Handle type="source" position={Position.Right} className="!h-1.5 !w-1.5 !border-0 !bg-indigo-400" />
    </div>
  );
}
const nodeTypes = { stage: StageNode };

export default function PipelineObservatory() {
  const [qRun, setRun] = useRunId();
  const runs = useApi(() => api.runs(), [], 3000);
  const runId = qRun ?? runs.data?.active ?? runs.data?.runs?.[0]?.id ?? null;
  const detail = useApi(() => (runId ? api.run(runId) : Promise.resolve(null)), [runId], 3000);
  const stream = useRunStream(runId);
  const [sel, setSel] = useState<number>(1);
  const [initialEvents, setInitial] = useState<J[]>([]);

  const stages: J[] = stream.stages.length ? stream.stages : detail.data?.stages ?? [];
  const events: J[] = stream.events.length ? stream.events : initialEvents;
  useEffect(() => { if (runId && !stream.events.length) api.events(runId).then((r) => setInitial(r.events)).catch(() => {}); }, [runId, stream.events.length]);
  useEffect(() => { const run = stages.find((s) => s.status === "running"); if (run) setSel(run.num); }, [stages.map((s) => s.status).join()]);

  const { nodes, edges } = useMemo(() => {
    const ns: Node[] = stages.map((s, i) => {
      const row = Math.floor(i / 6), col = i % 6;
      const x = (row % 2 === 0 ? col : 5 - col) * 205, y = row * 130;
      return { id: String(s.num), type: "stage", position: { x, y }, data: { ...s, selected: s.num === sel }, draggable: false };
    });
    const es: Edge[] = stages.slice(1).map((s, i) => ({
      id: `e${i + 1}`, source: String(i + 1), target: String(s.num), animated: s.status === "running",
      sourceHandle: undefined, markerEnd: { type: MarkerType.ArrowClosed, color: "#4f46e5" },
      style: { stroke: stages[i].status === "succeeded" ? "#34d399" : "#2f5080", strokeWidth: 1.6 },
    }));
    return { nodes: ns, edges: es };
  }, [stages, sel]);

  const cur = stages.find((s) => s.num === sel);
  const logs = events.filter((e) => e.stage_num === sel);
  const run = detail.data?.run;
  const failedCount = stages.filter((s) => s.status === "failed").length;

  return (
    <div className="space-y-5">
      <PageHeader title="Pipeline Observatory" subtitle="All sixteen stages with their real status, timing and logs. Everything here is streamed from persisted backend execution events — nothing is simulated."
        right={<div className="flex items-center gap-3">{run && <Badge status={run.status} />}<RunPicker runs={runs.data?.runs ?? []} value={runId ?? ""} onChange={setRun} /></div>} />
      <ErrorBox error={runs.error ?? detail.error} />
      {!runId && !runs.loading && <Card className="card-pad text-center text-sm text-mute">No pipeline runs yet. Go to the Command Center and press START GENERATION.</Card>}
      {runId && (
        <>
          <Card className="overflow-hidden"><div className="h-[330px]">
            <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} fitView fitViewOptions={{ padding: 0.12 }} proOptions={{ hideAttribution: true }}
              onNodeClick={(_, n) => setSel(Number(n.id))} nodesConnectable={false} minZoom={0.4}>
              <Background color="#1b2f52" gap={22} /><Controls showInteractive={false} />
            </ReactFlow>
          </div></Card>
          <div className="grid gap-4 lg:grid-cols-5">
            <Card className="card-pad lg:col-span-2">
              {cur ? (<>
                <div className="flex items-start justify-between gap-3"><div><div className="h-label">Stage {cur.num} · {cur.key}</div><h3 className="mt-1 text-lg font-semibold text-white">{cur.name}</h3></div><Badge status={cur.status} /></div>
                <div className="mt-4">
                  <KV k="Started" v={fmtTime(cur.started_at)} /><KV k="Ended" v={fmtTime(cur.ended_at)} /><KV k="Duration" v={fmtDur(cur.duration_s)} />
                </div>
                {cur.error && <div className="mt-3 rounded-lg border border-bad/40 bg-bad/10 p-3 text-xs text-bad"><div className="mb-1 font-semibold">Error</div><pre className="mono whitespace-pre-wrap">{cur.error}</pre></div>}
                <div className="mt-4"><div className="h-label mb-2">Output summary</div>
                  {cur.summary && Object.keys(cur.summary).length ? <pre className="mono max-h-72 overflow-auto rounded-lg border border-line bg-ink-950/90 p-3 text-slate-300">{JSON.stringify(cur.summary, null, 2)}</pre>
                    : <p className="text-xs text-mute">{cur.status === "pending" ? "Not started." : cur.status === "skipped" ? "Skipped: an earlier stage failed." : "No summary yet."}</p>}</div>
              </>) : <p className="text-sm text-mute">Select a stage.</p>}
            </Card>
            <Card className="card-pad lg:col-span-3">
              <div className="mb-3 flex items-center justify-between"><div className="h-label">Logs · stage {sel} ({logs.length})</div>
                <span className="text-xs text-mute">{failedCount ? `${failedCount} failed stage(s)` : stream.done ? "run finished" : "live"}</span></div>
              <div className="mono max-h-[26rem] space-y-0.5 overflow-auto rounded-lg border border-line bg-ink-950/90 p-3">
                {logs.length ? logs.map((e) => (
                  <div key={e.id} className={clsx("flex gap-2 leading-5", e.level === "error" ? "text-rose-300" : e.level === "warning" ? "text-amber-300" : "text-slate-300")}>
                    <span className="shrink-0 text-mute">{new Date(e.ts * 1000).toLocaleTimeString()}</span><span className="whitespace-pre-wrap break-words">{e.message}</span></div>
                )) : <div className="text-mute">No log lines for this stage yet.</div>}
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}

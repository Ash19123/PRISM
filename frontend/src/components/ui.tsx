import clsx from "clsx";
import { Check, X, Minus, Loader2, Clock, CircleDashed } from "lucide-react";
import type { ReactNode } from "react";
import type { J } from "../types";

export function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-label="PRISM">
      <defs>
        <linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#4db7f8" /><stop offset="1" stopColor="#0284c7" /></linearGradient>
      </defs>
      <path d="M16 4 28 25H4z" fill="rgba(45,168,245,.12)" stroke="url(#lg)" strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M16 4v21M9.6 14.6h12.8" stroke="url(#lg)" strokeWidth="1.5" />
      <path d="M2 17l9-3" stroke="#9bd8fb" strokeWidth="1.2" strokeLinecap="round" />
      <path d="M22.4 14.6 30 11M22.4 14.6 30 16.5M22.4 14.6 30 22" stroke="#0284c7" strokeWidth="1" strokeLinecap="round" opacity=".7" />
    </svg>
  );
}

const TONES: Record<string, string> = {
  passed: "border-ok/40 bg-ok/10 text-ok", succeeded: "border-ok/40 bg-ok/10 text-ok", certified: "border-ok/40 bg-ok/10 text-ok",
  accepted: "border-ok/40 bg-ok/10 text-ok", completed: "border-ok/40 bg-ok/10 text-ok",
  failed: "border-bad/40 bg-bad/10 text-bad", rejected: "border-bad/40 bg-bad/10 text-bad",
  running: "border-indigo-400/50 bg-indigo-500/10 text-indigo-300", active: "border-indigo-400/50 bg-indigo-500/10 text-indigo-300",
  not_run: "border-line bg-ink-800 text-mute", pending: "border-line bg-ink-800 text-mute", skipped: "border-line bg-ink-800 text-mute",
  incomplete: "border-warn/40 bg-warn/10 text-warn", completed_with_shortfall: "border-warn/40 bg-warn/10 text-warn",
  observed: "border-sky-400/40 bg-sky-500/10 text-sky-300", llm: "border-violet-400/40 bg-violet-500/10 text-violet-300",
};
const LABEL: Record<string, string> = { not_run: "NOT RUN", completed_with_shortfall: "SHORTFALL" };

export function Badge({ status, label, className }: { status: string; label?: string; className?: string }) {
  const t = TONES[status] ?? "border-line bg-ink-800 text-slate-300";
  const text = label ?? LABEL[status] ?? status.replace(/_/g, " ").toUpperCase();
  return (
    <span className={clsx("chip tracking-wide", t, className)}>
      <StatusIcon status={status} size={11} />{text}
    </span>
  );
}

export function StatusIcon({ status, size = 14 }: { status: string; size?: number }) {
  if (["passed", "succeeded", "certified", "accepted", "completed"].includes(status)) return <Check size={size} />;
  if (["failed", "rejected"].includes(status)) return <X size={size} />;
  if (["running", "active"].includes(status)) return <Loader2 size={size} className="animate-spin" />;
  if (["not_run", "skipped"].includes(status)) return <Minus size={size} />;
  if (status === "pending") return <Clock size={size} />;
  return <CircleDashed size={size} />;
}

export function Card({ children, className, glow }: { children: ReactNode; className?: string; glow?: boolean }) {
  return <section className={clsx("card", glow && "shadow-glow", className)}>{children}</section>;
}

export function Section({ title, hint, right, children, className }: { title: ReactNode; hint?: ReactNode; right?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <Card className={clsx("card-pad", className)}>
      <div className="mb-4 flex items-start justify-between gap-3">
        <div><h3 className="text-[15px] font-semibold text-white">{title}</h3>{hint && <p className="mt-0.5 text-xs text-mute">{hint}</p>}</div>
        {right}
      </div>
      {children}
    </Card>
  );
}

export function Stat({ label, value, sub, tone }: { label: string; value: ReactNode; sub?: ReactNode; tone?: "ok" | "bad" | "warn" | "indigo" }) {
  const c = { ok: "text-ok", bad: "text-bad", warn: "text-warn", indigo: "text-indigo-300" }[tone ?? "indigo"];
  return (
    <Card className="card-pad">
      <div className="h-label">{label}</div>
      <div className={clsx("mt-2 text-3xl font-semibold tabular-nums", c)}>{value}</div>
      {sub && <div className="mt-1 text-xs text-mute">{sub}</div>}
    </Card>
  );
}

export function PageHeader({ title, subtitle, right }: { title: string; subtitle?: ReactNode; right?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="bg-gradient-to-r from-white via-indigo-100 to-violet-300 bg-clip-text text-2xl font-semibold tracking-tight text-transparent">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-sm text-mute">{subtitle}</p>}
      </div>
      {right}
    </header>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <Card className="card-pad text-center">
      <div className="mx-auto max-w-lg py-8"><div className="text-base font-semibold text-white">{title}</div><div className="mt-2 text-sm text-mute">{children}</div></div>
    </Card>
  );
}

export function ErrorBox({ error }: { error: string | null }) {
  if (!error) return null;
  return <div className="rounded-lg border border-bad/40 bg-bad/10 px-4 py-3 text-sm text-bad">API error: {error}</div>;
}

export function Tabs({ tabs, value, onChange }: { tabs: { id: string; label: ReactNode }[]; value: string; onChange: (id: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1 rounded-lg border border-line bg-ink-900/70 p-1">
      {tabs.map((t) => <button key={t.id} onClick={() => onChange(t.id)} className={clsx("tab", value === t.id && "tab-active")}>{t.label}</button>)}
    </div>
  );
}

export function Code({ children, lang, maxH = "28rem" }: { children: string; lang?: string; maxH?: string }) {
  const isDiff = lang === "diff";
  const lines = (children ?? "").split("\n");
  return (
    <pre className="mono overflow-auto rounded-lg border border-line bg-ink-950/90 p-3 leading-5" style={{ maxHeight: maxH }}>
      {lines.map((l, i) => {
        let cls = "text-slate-300";
        if (isDiff) {
          if (l.startsWith("+") && !l.startsWith("+++")) cls = "bg-ok/10 text-emerald-300";
          else if (l.startsWith("-") && !l.startsWith("---")) cls = "bg-bad/10 text-rose-300";
          else if (l.startsWith("@@")) cls = "text-violet-300";
          else if (l.startsWith("diff ") || l.startsWith("index ") || l.startsWith("---") || l.startsWith("+++")) cls = "text-mute";
        }
        return <div key={i} className={cls}>{l || " "}</div>;
      })}
    </pre>
  );
}

export function KV({ k, v, mono }: { k: string; v: ReactNode; mono?: boolean }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-line/60 py-1.5 text-sm last:border-0">
      <span className="text-mute">{k}</span><span className={clsx("text-right text-slate-200", mono && "mono break-all")}>{v}</span>
    </div>
  );
}

export function fmtDur(s?: number | null) {
  if (s === undefined || s === null) return "—";
  if (s < 1) return `${Math.round(s * 1000)} ms`;
  if (s < 90) return `${s.toFixed(1)} s`;
  return `${Math.floor(s / 60)}m ${Math.round(s % 60)}s`;
}
export function fmtTime(ts?: number | null) {
  return ts ? new Date(ts * 1000).toLocaleTimeString() : "—";
}
export function fmtDateTime(ts?: number | null) {
  return ts ? new Date(ts * 1000).toLocaleString() : "—";
}
export function short(sha?: string, n = 10) { return sha ? sha.slice(0, n) : "—"; }

export function Pill({ children, tone = "slate" }: { children: ReactNode; tone?: "slate" | "indigo" | "violet" | "ok" | "bad" }) {
  const t = { slate: "border-line text-slate-300", indigo: "border-indigo-400/40 text-indigo-300", violet: "border-violet-400/40 text-violet-300", ok: "border-ok/40 text-ok", bad: "border-bad/40 text-bad" }[tone];
  return <span className={clsx("chip bg-ink-900/60", t)}>{children}</span>;
}

export function RunPicker({ runs, value, onChange }: { runs: J[]; value: string; onChange: (v: string) => void }) {
  if (!runs?.length) return null;
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} className="rounded-lg border border-line bg-ink-800 px-3 py-1.5 text-xs text-slate-200 outline-none focus:border-indigo-500">
      {runs.map((r) => <option key={r.id} value={r.id}>{r.id} · {r.status}</option>)}
    </select>
  );
}

import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, PolarAngleAxis, PolarGrid, Radar, RadarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Info } from "lucide-react";
import clsx from "clsx";
import type { J } from "../types";

const TT = { background: "#0e1c36", border: "1px solid #1b2f52", borderRadius: 8, fontSize: 12 };

export function Gauge({ value, label }: { value: number; label: string }) {
  const r = 78, c = Math.PI * r, v = Math.max(0, Math.min(100, value)) / 100;
  return (
    <div className="relative mx-auto w-full max-w-[290px]">
      <svg viewBox="0 0 200 120" className="w-full">
        <defs><linearGradient id="gg" x1="0" x2="1"><stop offset="0" stopColor="#1587d8" /><stop offset="1" stopColor="#38bdf8" /></linearGradient></defs>
        <path d="M22 104A78 78 0 0 1 178 104" fill="none" stroke="#1a3052" strokeWidth="14" strokeLinecap="round" />
        <path d="M22 104A78 78 0 0 1 178 104" fill="none" stroke="url(#gg)" strokeWidth="14" strokeLinecap="round" strokeDasharray={`${c * v} ${c}`} />
      </svg>
      <div className="absolute inset-x-0 bottom-1 text-center">
        <div className="text-xs font-medium text-slate-300">{label}</div>
        <div className="text-5xl font-semibold leading-none text-white">{Math.round(value)}<span className="text-xl font-normal text-mute">/100</span></div>
      </div>
    </div>
  );
}

const TONE = { ok: ["#34d399", "bg-ok/15 text-ok border-ok/40"], blue: ["#2da8f5", "bg-indigo-500/15 text-indigo-300 border-indigo-400/40"], warn: ["#fbbf24", "bg-warn/15 text-warn border-warn/40"] } as const;

export function IndexCard({ label, value, series, tone = "blue" }: { label: string; value: number; series: number[]; tone?: keyof typeof TONE }) {
  const [color, chip] = TONE[tone];
  const data = series.map((y, i) => ({ i, y }));
  const id = `sp-${label.replace(/\W/g, "")}`;
  return (
    <div className={clsx("rounded-xl border bg-ink-850/80 p-3", tone === "warn" ? "border-warn/40" : tone === "ok" ? "border-ok/30" : "border-indigo-500/40")}>
      <div className="text-[11px] font-medium text-slate-300">{label}</div>
      <div className="mt-1.5 flex items-center gap-2"><span className={clsx("inline-flex h-7 min-w-[52px] items-center justify-center rounded-full border px-2 text-lg font-semibold", chip)}>{Math.round(value)}</span></div>
      <div className="mt-1 h-9"><ResponsiveContainer><AreaChart data={data} margin={{ top: 4, bottom: 0, left: 0, right: 0 }}>
        <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={color} stopOpacity={0.35} /><stop offset="1" stopColor={color} stopOpacity={0} /></linearGradient></defs>
        <YAxis hide domain={["dataMin - 5", 100]} /><Area dataKey="y" type="monotone" stroke={color} strokeWidth={1.8} fill={`url(#${id})`} isAnimationActive={false} />
      </AreaChart></ResponsiveContainer></div>
    </div>
  );
}

export function Panel({ title, hint, children, className }: { title: string; hint?: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={clsx("rounded-xl border border-indigo-500/25 bg-ink-850/80 p-4", className)}>
      <div className="mb-2 flex items-center justify-between"><h3 className="text-sm font-semibold text-white">{title}</h3>{hint && <span title={hint}><Info size={14} className="text-mute" /></span>}</div>
      {children}
    </section>
  );
}

export function Radar7({ data }: { data: { axis: string; v: number }[] }) {
  return (
    <div className="h-64"><ResponsiveContainer><RadarChart data={data} outerRadius="60%">
      <PolarGrid stroke="#234066" /><PolarAngleAxis dataKey="axis" tick={{ fill: "#a9bbd6", fontSize: 11 }} />
      <Tooltip contentStyle={TT} formatter={(v: any) => [`${v}%`, "pass rate"]} />
      <Radar dataKey="v" stroke="#2da8f5" fill="#2da8f5" fillOpacity={0.3} dot={{ r: 3, fill: "#2da8f5" }} isAnimationActive={false} />
    </RadarChart></ResponsiveContainer></div>
  );
}

export function TaskBars({ rows }: { rows: { name: string; v: number }[] }) {
  return (
    <div style={{ height: Math.max(150, rows.length * 34 + 40) }}><ResponsiveContainer><BarChart data={rows} layout="vertical" margin={{ left: 0, right: 24 }}>
      <CartesianGrid stroke="#1b2f52" horizontal={false} /><XAxis type="number" domain={[0, 100]} stroke="#8fa3c4" fontSize={11} tickLine={false} />
      <YAxis type="category" dataKey="name" stroke="#a9bbd6" fontSize={11} width={150} tickLine={false} axisLine={false} />
      <Tooltip contentStyle={TT} cursor={{ fill: "rgba(45,168,245,.08)" }} formatter={(v: any) => [`${v}%`, "mutation score"]} />
      <Bar dataKey="v" radius={[0, 3, 3, 0]} barSize={14} label={{ position: "right", fill: "#cbd5e1", fontSize: 11 }}>
        {rows.map((r, i) => <Cell key={i} fill={r.v >= 80 ? "#2da8f5" : "#fbbf24"} />)}</Bar>
    </BarChart></ResponsiveContainer></div>
  );
}

export function dashboardMetrics(certs: J[], proposed: number, accepted: number) {
  const pct = (n: number, d: number) => (d ? (100 * n) / d : 0);
  const n = certs.length;
  const checks = ["provenance", "novelty", "baseline", "oracle", "regression", "mutation", "diversity"];
  const radar = checks.map((k) => ({ axis: k[0].toUpperCase() + k.slice(1), v: Math.round(pct(certs.filter((c) => c[k]?.status === "passed").length, n)) }));
  const mut = certs.map((c) => Math.round((c.mutation?.score ?? 0) * 100));
  const reg = certs.map((c) => Math.round(pct(c.regression?.oracle_passing ?? 0, c.regression?.baseline_passing ?? 0)));
  const harbor = certs.map((c) => (c.baseline?.reward === 0 && c.oracle?.reward === 1 ? 100 : 0));
  const avg = (a: number[]) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0);
  const certified = certs.filter((c) => c.overall_status === "certified").length;
  // Proof score: certified share of the required five, scaled by mean mutation strength.
  const score = pct(certified, Math.max(5, n)) * (avg(mut) / 100);
  return { radar, mut, reg, harbor, avg, score, certified, yieldPct: pct(accepted, proposed) };
}

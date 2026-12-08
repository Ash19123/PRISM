import { useState } from "react";
import { NavLink, Route, Routes, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { Activity, Bell, Boxes, Search, FlaskConical, GitCompareArrows, LayoutDashboard, PackageCheck, ScanSearch, ShieldCheck, Workflow } from "lucide-react";
import clsx from "clsx";
import { Logo, Badge } from "./components/ui";
import { useApi } from "./hooks/useApi";
import { api } from "./services/api";
import CommandCenter from "./pages/CommandCenter";
import PipelineObservatory from "./pages/PipelineObservatory";
import RepoIntelligence from "./pages/RepoIntelligence";
import TaskStudio from "./pages/TaskStudio";
import ProofLab from "./pages/ProofLab";
import DiversityEngine from "./pages/DiversityEngine";
import ExportCenter from "./pages/ExportCenter";

const NAV = [
  { to: "/", label: "Command Center", icon: LayoutDashboard, end: true },
  { to: "/pipeline", label: "Pipeline Observatory", icon: Workflow },
  { to: "/repository", label: "Repository Intelligence", icon: ScanSearch },
  { to: "/tasks", label: "Feature Task Studio", icon: FlaskConical },
  { to: "/proof", label: "Proof Laboratory", icon: ShieldCheck },
  { to: "/diversity", label: "Diversity Engine", icon: GitCompareArrows },
  { to: "/exports", label: "Harbor Export Center", icon: PackageCheck },
];

function Shell() {
  const { data: health } = useApi(() => api.health(), [], 15000);
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const jump = () => { const hit = NAV.find((n) => n.label.toLowerCase().includes(q.trim().toLowerCase())); if (hit && q.trim()) { nav(hit.to); setQ(""); } };
  const qs = sp.get("run") ? `?run=${sp.get("run")}` : "";
  return (
    <div className="flex h-full">
      <aside className="hidden w-56 shrink-0 flex-col border-r border-line bg-ink-900/70 backdrop-blur md:flex">
        <div className="flex items-center gap-2.5 px-4 py-4">
          <Logo size={28} />
          <div>
            <div className="text-sm font-semibold tracking-[0.2em] text-white">PRISM</div>
            <div className="text-[9px] uppercase tracking-[0.14em] text-indigo-300">Generate · Challenge · Verify</div>
          </div>
        </div>
        <nav className="mt-2 flex flex-1 flex-col gap-1 px-3">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to + qs} end={end}
              className={({ isActive }) => clsx("flex items-center gap-2.5 rounded-md px-3 py-2 text-[13px] font-medium transition",
                isActive ? "bg-gradient-to-r from-indigo-500/20 to-violet-500/10 text-white shadow-[inset_0_0_0_1px_rgba(45,168,245,.45)]" : "text-mute hover:bg-ink-800 hover:text-slate-100")}>
              <Icon size={17} />{label}
            </NavLink>
          ))}
        </nav>
        <div className="space-y-2 border-t border-line px-5 py-4 text-xs text-mute">
          <div className="flex items-center justify-between"><span className="flex items-center gap-2"><Boxes size={13} />Docker</span>
            <Badge status={health ? (health.read_only ? "not_run" : health.docker.available ? "passed" : "failed") : "pending"} label={health ? (health.read_only ? "NOT HOSTED" : health.docker.available ? "READY" : "DOWN") : "…"} /></div>
          <div className="flex items-center justify-between"><span className="flex items-center gap-2"><Activity size={13} />Harbor</span>
            <span className="mono text-slate-300">{health?.read_only ? "recorded" : health?.harbor?.version ?? "—"}</span></div>
          <div className="flex items-center justify-between"><span>LLM</span>
            <Badge status={health?.llm?.configured ? "passed" : "not_run"} label={health?.llm?.configured ? "CONFIGURED" : "NOT CONFIGURED"} /></div>
        </div>
      </aside>
      <main className="min-w-0 flex-1 overflow-y-auto">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-4 border-b border-line bg-ink-900/85 px-6 py-3 backdrop-blur">
          <div className="flex w-full max-w-xs items-center gap-2 rounded-lg border border-line bg-ink-850 px-3 py-1.5 text-sm text-mute focus-within:border-indigo-500/60">
            <Search size={14} /><input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && jump()} placeholder="Jump to page…" className="w-full bg-transparent text-slate-200 outline-none placeholder:text-mute" />
          </div>
          <div className="flex items-center gap-3 text-xs text-mute">
            <span className="hidden sm:inline">Baseline <span className="mono text-slate-300">pallets/click@cf19179e</span></span>
            <Bell size={16} /><span className="flex h-7 w-7 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-indigo-600 text-[11px] font-semibold text-white">P</span>
          </div>
        </header>
        {health?.read_only && (
          <div className="border-b border-warn/30 bg-warn/10 px-6 py-2 text-xs text-warn">
            <b>Read-only showcase.</b> You are viewing the results of a recorded pipeline run. Starting a new run needs Docker and Harbor: clone{" "}
            <a className="underline" href="https://github.com/Ash19123/PRISM" target="_blank" rel="noreferrer">the repository</a> and run it locally.
          </div>
        )}
        <div className="mx-auto max-w-[1400px] px-6 py-6">
          <Routes>
            <Route path="/" element={<CommandCenter health={health} />} />
            <Route path="/pipeline" element={<PipelineObservatory />} />
            <Route path="/repository" element={<RepoIntelligence health={health} />} />
            <Route path="/tasks" element={<TaskStudio />} />
            <Route path="/proof" element={<ProofLab />} />
            <Route path="/diversity" element={<DiversityEngine />} />
            <Route path="/exports" element={<ExportCenter />} />
            <Route path="*" element={<Navigate to="/" />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}
export default Shell;

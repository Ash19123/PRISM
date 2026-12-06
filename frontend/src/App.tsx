import { NavLink, Route, Routes, Navigate, useSearchParams } from "react-router-dom";
import { Activity, Boxes, FlaskConical, GitCompareArrows, LayoutDashboard, PackageCheck, ScanSearch, ShieldCheck, Workflow } from "lucide-react";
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
  const qs = sp.get("run") ? `?run=${sp.get("run")}` : "";
  return (
    <div className="flex h-full">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-line bg-ink-900/70 backdrop-blur md:flex">
        <div className="flex items-center gap-3 px-5 py-5">
          <Logo size={34} />
          <div>
            <div className="text-lg font-semibold tracking-[0.2em] text-white">PRISM</div>
            <div className="text-[10px] uppercase tracking-[0.18em] text-indigo-300">Generate · Challenge · Verify</div>
          </div>
        </div>
        <nav className="mt-2 flex flex-1 flex-col gap-1 px-3">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to + qs} end={end}
              className={({ isActive }) => clsx("flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition",
                isActive ? "bg-gradient-to-r from-indigo-500/20 to-violet-500/10 text-white shadow-[inset_0_0_0_1px_rgba(99,102,241,.45)]" : "text-mute hover:bg-ink-800 hover:text-slate-100")}>
              <Icon size={17} />{label}
            </NavLink>
          ))}
        </nav>
        <div className="space-y-2 border-t border-line px-5 py-4 text-xs text-mute">
          <div className="flex items-center justify-between"><span className="flex items-center gap-2"><Boxes size={13} />Docker</span>
            <Badge status={health ? (health.docker.available ? "passed" : "failed") : "pending"} label={health ? (health.docker.available ? "READY" : "DOWN") : "…"} /></div>
          <div className="flex items-center justify-between"><span className="flex items-center gap-2"><Activity size={13} />Harbor</span>
            <span className="mono text-slate-300">{health?.harbor?.version ?? "—"}</span></div>
          <div className="flex items-center justify-between"><span>LLM</span>
            <Badge status={health?.llm?.configured ? "passed" : "not_run"} label={health?.llm?.configured ? "CONFIGURED" : "NOT CONFIGURED"} /></div>
        </div>
      </aside>
      <main className="min-w-0 flex-1 overflow-y-auto">
        <div className="mx-auto max-w-[1400px] px-6 py-7">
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

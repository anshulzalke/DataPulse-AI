import React from "react";
import {
  Activity,
  BarChart3,
  BookOpen,
  Database,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import type { PageKey } from "../../types";

interface SidebarProps {
  activePage: PageKey;
  onSelectPage: (page: PageKey) => void;
  onOpenCopilot: () => void;
  dbConnected: boolean | null;
}

const NAV_ITEMS: { key: PageKey; label: string; description: string; icon: React.ComponentType<{ className?: string }> }[] = [
  {
    key: "dashboard",
    label: "Executive Dashboard",
    description: "Revenue, margin & category KPIs",
    icon: BarChart3,
  },
  {
    key: "quality",
    label: "Data Quality",
    description: "Validation rules & alerts",
    icon: ShieldCheck,
  },
  {
    key: "monitoring",
    label: "Pipeline Monitoring",
    description: "Airflow DAGs & ETL telemetry",
    icon: Activity,
  },
  {
    key: "knowledge",
    label: "Knowledge Base",
    description: "pgvector RAG documents",
    icon: BookOpen,
  },
];

export const Sidebar: React.FC<SidebarProps> = ({
  activePage,
  onSelectPage,
  onOpenCopilot,
  dbConnected,
}) => {
  return (
    <aside className="flex h-full w-72 shrink-0 flex-col bg-slate-950 text-slate-100 border-r border-slate-800">
      {/* Brand */}
      <div className="flex items-center gap-3 px-6 py-5 border-b border-slate-800/80">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-500 shadow-lg shadow-indigo-500/20">
          <Database className="h-5 w-5 text-white" />
        </div>
        <div>
          <div className="flex items-center gap-2">
            <span className="text-base font-bold tracking-tight text-white">DataPulse AI</span>
            <span className="rounded bg-indigo-500/20 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-indigo-300">
              v1.0
            </span>
          </div>
          <p className="text-xs text-slate-400">Star Schema &amp; AI Copilot</p>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1.5 px-3 py-5">
        <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
          Workspace
        </p>
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activePage === item.key;
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => onSelectPage(item.key)}
              className={`group flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-left transition-all ${
                isActive
                  ? "bg-indigo-600 text-white shadow-md shadow-indigo-600/25"
                  : "text-slate-300 hover:bg-slate-900 hover:text-white"
              }`}
            >
              <Icon
                className={`h-5 w-5 shrink-0 ${
                  isActive ? "text-white" : "text-slate-400 group-hover:text-cyan-400"
                }`}
              />
              <div className="min-w-0">
                <div className="text-sm font-medium leading-tight">{item.label}</div>
                <div
                  className={`truncate text-[11px] ${
                    isActive ? "text-indigo-100" : "text-slate-500 group-hover:text-slate-400"
                  }`}
                >
                  {item.description}
                </div>
              </div>
            </button>
          );
        })}

        <div className="pt-5">
          <button
            type="button"
            onClick={onOpenCopilot}
            className="flex w-full items-center justify-between rounded-xl border border-cyan-500/30 bg-gradient-to-r from-indigo-600/20 to-cyan-500/20 px-3.5 py-3 text-left transition hover:border-cyan-400/60 hover:from-indigo-600/30 hover:to-cyan-500/30"
          >
            <div className="flex items-center gap-2.5">
              <Sparkles className="h-5 w-5 text-cyan-400" />
              <div>
                <div className="text-sm font-semibold text-white">AI Copilot</div>
                <div className="text-[11px] text-cyan-200/80">NL2SQL &amp; RAG Chat</div>
              </div>
            </div>
            <span className="rounded-md bg-cyan-500/20 px-2 py-0.5 text-[10px] font-semibold text-cyan-300">
              Ask
            </span>
          </button>
        </div>
      </nav>

      {/* Warehouse Status Footer */}
      <div className="border-t border-slate-800/80 px-5 py-4">
        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-400">PostgreSQL + pgvector</span>
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span
              className={`h-2 w-2 rounded-full ${
                dbConnected === true
                  ? "bg-emerald-400"
                  : dbConnected === false
                  ? "bg-rose-400"
                  : "bg-amber-400 animate-pulse"
              }`}
            />
            <span
              className={
                dbConnected === true
                  ? "text-emerald-400"
                  : dbConnected === false
                  ? "text-rose-400"
                  : "text-amber-300"
              }
            >
              {dbConnected === true ? "Connected" : dbConnected === false ? "Offline" : "Checking"}
            </span>
          </span>
        </div>
      </div>
    </aside>
  );
};

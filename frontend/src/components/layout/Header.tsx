import React from "react";
import { RefreshCw, Sparkles } from "lucide-react";
import type { PageKey } from "../../types";

interface HeaderProps {
  activePage: PageKey;
  onRefresh: () => void;
  onOpenCopilot: () => void;
  isRefreshing?: boolean;
}

const PAGE_META: Record<PageKey, { title: string; subtitle: string }> = {
  dashboard: {
    title: "Executive Analytics Dashboard",
    subtitle: "Star-schema revenue performance, margins, and regional insights",
  },
  quality: {
    title: "Data Quality & Reliability",
    subtitle: "Automated staging validation rules, anomaly quarantine, and audit scores",
  },
  monitoring: {
    title: "Pipeline & Airflow Monitoring",
    subtitle: "Real-time DAG execution telemetry, throughput, and failure diagnostics",
  },
  knowledge: {
    title: "RAG Knowledge Base",
    subtitle: "Upload business reports and technical specs indexed in pgvector",
  },
};

export const Header: React.FC<HeaderProps> = ({
  activePage,
  onRefresh,
  onOpenCopilot,
  isRefreshing = false,
}) => {
  const meta = PAGE_META[activePage];

  return (
    <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white/90 px-6 py-4 backdrop-blur">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-slate-900">{meta.title}</h1>
        <p className="text-xs text-slate-500 mt-0.5">{meta.subtitle}</p>
      </div>

      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onRefresh}
          disabled={isRefreshing}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
          Refresh
        </button>

        <button
          type="button"
          onClick={onOpenCopilot}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm shadow-indigo-600/20 transition hover:bg-indigo-700"
        >
          <Sparkles className="h-3.5 w-3.5" />
          Open AI Copilot
        </button>
      </div>
    </header>
  );
};

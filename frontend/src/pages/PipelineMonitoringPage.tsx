import React, { useCallback, useEffect, useState } from "react";
import { Activity, AlertCircle, Clock, DatabaseZap, Layers } from "lucide-react";
import { DagRunsTable } from "../components/monitoring/DagRunsTable";
import { PipelineHealthChart } from "../components/monitoring/PipelineHealthChart";
import { extractApiError, monitoringApi } from "../services/api";
import type { DataQualityLogItem, PipelineRunsResponse } from "../types";

interface PipelineMonitoringPageProps {
  refreshSignal: number;
}

const EMPTY_PIPELINES: PipelineRunsResponse = {
  summary: {
    total_runs: 0,
    successful_runs: 0,
    failed_runs: 0,
    partial_success_runs: 0,
    success_rate_pct: 0,
    avg_duration_seconds: 0,
    total_records_loaded: 0,
    total_records_rejected: 0,
    latest_status: null,
  },
  runs: [],
};

export const PipelineMonitoringPage: React.FC<PipelineMonitoringPageProps> = ({
  refreshSignal,
}) => {
  const [pipelines, setPipelines] = useState<PipelineRunsResponse>(EMPTY_PIPELINES);
  const [qualityLogs, setQualityLogs] = useState<DataQualityLogItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  const loadMonitoring = useCallback(async () => {
    setError(null);
    try {
      const [pipeRes, qualRes] = await Promise.all([
        monitoringApi.getPipelines({ limit: 50 }),
        monitoringApi.getQualityLogs({ limit: 100 }),
      ]);
      setPipelines(pipeRes);
      setQualityLogs(qualRes.logs);
    } catch (err) {
      setError(extractApiError(err, "Failed to load pipeline monitoring telemetry."));
    }
  }, []);

  useEffect(() => {
    void loadMonitoring();
  }, [loadMonitoring, refreshSignal]);

  const { summary } = pipelines;

  return (
    <div className="space-y-6">
      {error && (
        <div className="flex items-center justify-between rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-amber-600" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => void loadMonitoring()}
            className="rounded-md bg-amber-100 px-2.5 py-1 font-medium hover:bg-amber-200"
          >
            Retry
          </button>
        </div>
      )}

      {/* Telemetry Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Total Runs
            </span>
            <Activity className="h-4 w-4 text-indigo-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900 tabular-nums">{summary.total_runs}</p>
          <p className="mt-1 text-xs text-slate-500">
            Latest status: <span className="font-medium">{summary.latest_status || "—"}</span>
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Success Rate
            </span>
            <Layers className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-emerald-600 tabular-nums">
            {summary.success_rate_pct.toFixed(1)}%
          </p>
          <p className="mt-1 text-xs text-slate-500">{summary.failed_runs} failed runs</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Avg Duration
            </span>
            <Clock className="h-4 w-4 text-cyan-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900 tabular-nums">
            {summary.avg_duration_seconds.toFixed(2)}s
          </p>
          <p className="mt-1 text-xs text-slate-500">Per DAG execution</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Records Loaded
            </span>
            <DatabaseZap className="h-4 w-4 text-violet-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900 tabular-nums">
            {summary.total_records_loaded.toLocaleString()}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {summary.total_records_rejected.toLocaleString()} quarantined
          </p>
        </div>
      </div>

      <PipelineHealthChart pipelineSummary={summary} qualityLogs={qualityLogs} />

      <DagRunsTable runs={pipelines.runs} />
    </div>
  );
};

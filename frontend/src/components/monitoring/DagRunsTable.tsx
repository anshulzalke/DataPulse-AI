import React from "react";
import type { PipelineRunItem } from "../../types";

interface DagRunsTableProps {
  runs: PipelineRunItem[];
}

const RUN_STATUS_CLASS: Record<string, string> = {
  success: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  partial_success: "bg-amber-50 text-amber-700 ring-amber-600/20",
  running: "bg-cyan-50 text-cyan-700 ring-cyan-600/20",
  failed: "bg-rose-50 text-rose-700 ring-rose-600/20",
  pending: "bg-slate-100 text-slate-700 ring-slate-400/20",
};

export const DagRunsTable: React.FC<DagRunsTableProps> = ({ runs }) => {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold text-slate-900">DAG Execution Logs</h2>
          <p className="text-xs text-slate-500">
            Pipeline run history from <code className="font-mono">ops.pipeline_runs</code>
          </p>
        </div>
        <span className="text-xs text-slate-500">{runs.length} runs</span>
      </div>

      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead>
            <tr className="text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
              <th className="py-2.5 pr-4">Run ID</th>
              <th className="py-2.5 px-3">Pipeline / DAG</th>
              <th className="py-2.5 px-3">Trigger</th>
              <th className="py-2.5 px-3">Status</th>
              <th className="py-2.5 px-3 text-right">Duration</th>
              <th className="py-2.5 px-3 text-right">Loaded</th>
              <th className="py-2.5 px-3 text-right">Rejected</th>
              <th className="py-2.5 pl-3">Started</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {runs.length === 0 ? (
              <tr>
                <td colSpan={8} className="py-10 text-center text-slate-400">
                  No DAG executions logged yet.
                </td>
              </tr>
            ) : (
              runs.map((run) => (
                <tr key={run.run_id} className="hover:bg-slate-50/70">
                  <td className="py-3 pr-4 font-mono text-xs text-slate-600">#{run.run_id}</td>
                  <td className="py-3 px-3">
                    <div className="font-medium text-slate-900">{run.pipeline_name}</div>
                    {run.error_message && (
                      <div className="mt-0.5 max-w-xs truncate text-xs text-rose-600" title={run.error_message}>
                        {run.error_message}
                      </div>
                    )}
                  </td>
                  <td className="py-3 px-3 text-xs text-slate-600">{run.trigger_type}</td>
                  <td className="py-3 px-3">
                    <span
                      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${
                        RUN_STATUS_CLASS[run.status] || "bg-slate-100 text-slate-700 ring-slate-300"
                      }`}
                    >
                      {run.status}
                    </span>
                  </td>
                  <td className="py-3 px-3 text-right tabular-nums text-slate-700">
                    {run.duration_seconds !== null ? `${run.duration_seconds.toFixed(2)}s` : "—"}
                  </td>
                  <td className="py-3 px-3 text-right tabular-nums font-medium text-slate-900">
                    {run.records_loaded.toLocaleString()}
                  </td>
                  <td className="py-3 px-3 text-right tabular-nums text-amber-600">
                    {run.records_rejected.toLocaleString()}
                  </td>
                  <td className="py-3 pl-3 text-xs text-slate-500 whitespace-nowrap">
                    {run.started_at ? new Date(run.started_at).toLocaleString() : "—"}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};

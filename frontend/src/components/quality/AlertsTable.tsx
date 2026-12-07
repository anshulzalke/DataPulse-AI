import React from "react";
import type { DataQualityLogItem } from "../../types";

interface AlertsTableProps {
  logs: DataQualityLogItem[];
}

const STATUS_BADGE: Record<string, string> = {
  passed: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  warned: "bg-amber-50 text-amber-700 ring-amber-600/20",
  failed: "bg-rose-50 text-rose-700 ring-rose-600/20",
};

const SEVERITY_BADGE: Record<string, string> = {
  info: "bg-slate-100 text-slate-700",
  warning: "bg-amber-100 text-amber-800",
  error: "bg-rose-100 text-rose-800",
  critical: "bg-red-600 text-white",
};

export const AlertsTable: React.FC<AlertsTableProps> = ({ logs }) => {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Data Quality Audit Logs</h2>
          <p className="text-xs text-slate-500">
            Validation checks logged in <code className="font-mono">ops.data_quality_logs</code>
          </p>
        </div>
        <span className="text-xs text-slate-500">{logs.length} checks shown</span>
      </div>

      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead>
            <tr className="text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
              <th className="py-2.5 pr-4">Table</th>
              <th className="py-2.5 px-3">Rule</th>
              <th className="py-2.5 px-3">Type</th>
              <th className="py-2.5 px-3">Severity</th>
              <th className="py-2.5 px-3">Status</th>
              <th className="py-2.5 px-3 text-right">Failed / Checked</th>
              <th className="py-2.5 pl-3">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {logs.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-10 text-center text-slate-400">
                  No data quality logs recorded yet.
                </td>
              </tr>
            ) : (
              logs.map((log) => (
                <tr key={log.log_id} className="hover:bg-slate-50/70">
                  <td className="py-3 pr-4 font-mono text-xs text-slate-800 whitespace-nowrap">
                    {log.schema_name}.{log.table_name}
                  </td>
                  <td className="py-3 px-3 font-medium text-slate-900 whitespace-nowrap">
                    {log.rule_name}
                  </td>
                  <td className="py-3 px-3 text-xs text-slate-600 whitespace-nowrap">
                    {log.rule_type}
                  </td>
                  <td className="py-3 px-3 whitespace-nowrap">
                    <span
                      className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ${
                        SEVERITY_BADGE[log.severity] || "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {log.severity}
                    </span>
                  </td>
                  <td className="py-3 px-3 whitespace-nowrap">
                    <span
                      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${
                        STATUS_BADGE[log.status] || "bg-slate-50 text-slate-700 ring-slate-300"
                      }`}
                    >
                      {log.status}
                    </span>
                  </td>
                  <td className="py-3 px-3 text-right tabular-nums text-slate-700 whitespace-nowrap">
                    <span className={log.records_failed > 0 ? "font-semibold text-rose-600" : ""}>
                      {log.records_failed.toLocaleString()}
                    </span>{" "}
                    / {log.records_checked.toLocaleString()}
                  </td>
                  <td className="py-3 pl-3 text-xs text-slate-600 max-w-md truncate" title={log.details || ""}>
                    {log.details || "—"}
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

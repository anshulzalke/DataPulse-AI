import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { DataQualityLogItem, PipelineMonitoringSummary } from "../../types";

interface PipelineHealthChartProps {
  pipelineSummary: PipelineMonitoringSummary;
  qualityLogs: DataQualityLogItem[];
}

const STATUS_COLORS: Record<string, string> = {
  Success: "#10b981",
  "Partial Success": "#f59e0b",
  Failed: "#ef4444",
};

const SEVERITY_COLORS: Record<string, string> = {
  info: "#06b6d4",
  warning: "#f59e0b",
  error: "#f97316",
  critical: "#dc2626",
};

export const PipelineHealthChart: React.FC<PipelineHealthChartProps> = ({
  pipelineSummary,
  qualityLogs,
}) => {
  const statusData = [
    { name: "Success", value: pipelineSummary.successful_runs },
    { name: "Partial Success", value: pipelineSummary.partial_success_runs },
    { name: "Failed", value: pipelineSummary.failed_runs },
  ].filter((d) => d.value > 0);

  const severityCounts = qualityLogs.reduce<Record<string, number>>((acc, log) => {
    const key = (log.severity || "info").toLowerCase();
    acc[key] = (acc[key] || 0) + 1;
    return acc;
  }, {});

  const severityData = ["info", "warning", "error", "critical"].map((sev) => ({
    severity: sev.charAt(0).toUpperCase() + sev.slice(1),
    key: sev,
    count: severityCounts[sev] || 0,
  }));

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      {/* Pipeline Run Status Donut */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Pipeline Run Status</h2>
            <p className="text-xs text-slate-500">
              Distribution across {pipelineSummary.total_runs} recorded runs
            </p>
          </div>
          <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700">
            {pipelineSummary.success_rate_pct.toFixed(1)}% Healthy
          </span>
        </div>

        {statusData.length === 0 ? (
          <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-slate-200 text-sm text-slate-400">
            No pipeline runs recorded yet.
          </div>
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={statusData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={58}
                  outerRadius={90}
                  paddingAngle={3}
                >
                  {statusData.map((entry) => (
                    <Cell
                      key={entry.name}
                      fill={STATUS_COLORS[entry.name] || "#6366f1"}
                    />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Alert Severity Breakdown */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Alert Severity Breakdown</h2>
            <p className="text-xs text-slate-500">
              Quality &amp; audit checks grouped by severity
            </p>
          </div>
          <span className="text-xs text-slate-500">{qualityLogs.length} checks</span>
        </div>

        {qualityLogs.length === 0 ? (
          <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-slate-200 text-sm text-slate-400">
            No quality audit alerts recorded yet.
          </div>
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={severityData} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="severity" tick={{ fontSize: 12, fill: "#64748b" }} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} tickLine={false} axisLine={false} />
                <Tooltip />
                <Bar dataKey="count" name="Checks" radius={[6, 6, 0, 0]}>
                  {severityData.map((item) => (
                    <Cell
                      key={item.key}
                      fill={SEVERITY_COLORS[item.key] || "#6366f1"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  );
};

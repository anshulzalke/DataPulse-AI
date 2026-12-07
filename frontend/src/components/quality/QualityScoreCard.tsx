import React from "react";
import { AlertTriangle, CheckCircle2, ShieldAlert, ShieldCheck } from "lucide-react";
import type { DataQualitySummary } from "../../types";

interface QualityScoreCardProps {
  summary: DataQualitySummary;
}

export const QualityScoreCard: React.FC<QualityScoreCardProps> = ({ summary }) => {
  const checked = summary.total_records_checked;
  const failed = summary.total_records_failed;
  const recordScore =
    checked > 0 ? Math.max(0, Math.min(100, ((checked - failed) / checked) * 100)) : summary.pass_rate_pct;

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Data Reliability
            </p>
            <p className="mt-2 text-2xl font-bold text-slate-900 tabular-nums">
              {recordScore.toFixed(1)}%
            </p>
          </div>
          <div className="rounded-xl bg-indigo-50 p-2.5 text-indigo-600">
            <ShieldCheck className="h-5 w-5" />
          </div>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          {checked.toLocaleString()} records checked
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Passed Rules
            </p>
            <p className="mt-2 text-2xl font-bold text-emerald-600 tabular-nums">
              {summary.passed_checks}
            </p>
          </div>
          <div className="rounded-xl bg-emerald-50 p-2.5 text-emerald-600">
            <CheckCircle2 className="h-5 w-5" />
          </div>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          {summary.pass_rate_pct.toFixed(1)}% rule pass rate
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Warnings
            </p>
            <p className="mt-2 text-2xl font-bold text-amber-600 tabular-nums">
              {summary.warned_checks}
            </p>
          </div>
          <div className="rounded-xl bg-amber-50 p-2.5 text-amber-600">
            <AlertTriangle className="h-5 w-5" />
          </div>
        </div>
        <p className="mt-3 text-xs text-slate-500">Soft SLA / threshold alerts</p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
              Failed / Quarantined
            </p>
            <p className="mt-2 text-2xl font-bold text-rose-600 tabular-nums">
              {summary.failed_checks}
            </p>
          </div>
          <div className="rounded-xl bg-rose-50 p-2.5 text-rose-600">
            <ShieldAlert className="h-5 w-5" />
          </div>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          {failed.toLocaleString()} failing records isolated
        </p>
      </div>
    </div>
  );
};

import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle } from "lucide-react";
import { AlertsTable } from "../components/quality/AlertsTable";
import { QualityScoreCard } from "../components/quality/QualityScoreCard";
import { extractApiError, monitoringApi } from "../services/api";
import type { DataQualityResponse } from "../types";

interface DataQualityPageProps {
  refreshSignal: number;
}

const EMPTY_QUALITY: DataQualityResponse = {
  summary: {
    total_checks: 0,
    passed_checks: 0,
    warned_checks: 0,
    failed_checks: 0,
    pass_rate_pct: 0,
    total_records_checked: 0,
    total_records_failed: 0,
  },
  logs: [],
};

export const DataQualityPage: React.FC<DataQualityPageProps> = ({ refreshSignal }) => {
  const [data, setData] = useState<DataQualityResponse>(EMPTY_QUALITY);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [tableFilter, setTableFilter] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadQuality = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await monitoringApi.getQualityLogs({
        limit: 150,
        status: statusFilter || undefined,
        table_name: tableFilter || undefined,
      });
      setData(res);
    } catch (err) {
      setError(extractApiError(err, "Failed to load data quality logs."));
    } finally {
      setLoading(false);
    }
  }, [statusFilter, tableFilter]);

  useEffect(() => {
    void loadQuality();
  }, [loadQuality, refreshSignal]);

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
            onClick={() => void loadQuality()}
            className="rounded-md bg-amber-100 px-2.5 py-1 font-medium hover:bg-amber-200"
          >
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="h-32 animate-pulse rounded-xl border border-slate-200 bg-white" />
          ))}
        </div>
      ) : (
        <QualityScoreCard summary={data.summary} />
      )}

      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Filters:
        </span>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Statuses</option>
          <option value="failed">Failed</option>
          <option value="warned">Warned</option>
          <option value="passed">Passed</option>
        </select>

        <select
          value={tableFilter}
          onChange={(e) => setTableFilter(e.target.value)}
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Tables</option>
          <option value="stg_sales">stg_sales</option>
          <option value="stg_customers">stg_customers</option>
          <option value="stg_products">stg_products</option>
          <option value="fact_sales">fact_sales</option>
          <option value="dim_customers">dim_customers</option>
        </select>
      </div>

      <AlertsTable logs={data.logs} />
    </div>
  );
};

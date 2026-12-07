import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, Globe2 } from "lucide-react";
import { CategoryBreakdown } from "../components/dashboard/CategoryBreakdown";
import { KpiCards } from "../components/dashboard/KpiCards";
import { SalesTrendChart } from "../components/dashboard/SalesTrendChart";
import { analyticsApi, extractApiError, monitoringApi } from "../services/api";
import type { AnalyticsOverviewResponse } from "../types";

interface ExecutiveDashboardProps {
  refreshSignal: number;
}

const EMPTY_OVERVIEW: AnalyticsOverviewResponse = {
  kpis: {
    total_revenue: 0,
    gross_revenue: 0,
    total_profit: 0,
    profit_margin_pct: 0,
    total_orders: 0,
    total_units_sold: 0,
    avg_order_value: 0,
    total_customers: 0,
    active_products: 0,
  },
  monthly_sales: [],
  category_performance: [],
  regional_sales: [],
};

export const ExecutiveDashboard: React.FC<ExecutiveDashboardProps> = ({ refreshSignal }) => {
  const [overview, setOverview] = useState<AnalyticsOverviewResponse>(EMPTY_OVERVIEW);
  const [reliabilityScore, setReliabilityScore] = useState<number | null>(null);
  const [qualityCheckCount, setQualityCheckCount] = useState<number>(0);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [overviewRes, qualityRes] = await Promise.all([
        analyticsApi.getOverview(),
        monitoringApi.getQualityLogs({ limit: 100 }).catch(() => null),
      ]);
      setOverview(overviewRes);
      if (qualityRes && qualityRes.summary.total_checks > 0) {
        const checked = qualityRes.summary.total_records_checked;
        const failed = qualityRes.summary.total_records_failed;
        const score =
          checked > 0
            ? Math.max(0, Math.min(100, ((checked - failed) / checked) * 100))
            : qualityRes.summary.pass_rate_pct;
        setReliabilityScore(Number(score.toFixed(1)));
        setQualityCheckCount(qualityRes.summary.total_checks);
      } else {
        setReliabilityScore(null);
        setQualityCheckCount(0);
      }
    } catch (err) {
      setError(extractApiError(err, "Unable to load executive analytics."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData, refreshSignal]);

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
            onClick={() => void loadData()}
            className="rounded-md bg-amber-100 px-2.5 py-1 font-medium text-amber-900 hover:bg-amber-200"
          >
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((idx) => (
            <div
              key={idx}
              className="h-32 animate-pulse rounded-xl border border-slate-200 bg-white p-5"
            />
          ))}
        </div>
      ) : (
        <KpiCards
          kpis={overview.kpis}
          reliabilityScorePct={reliabilityScore}
          qualityCheckCount={qualityCheckCount}
        />
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SalesTrendChart data={overview.monthly_sales} />
        <CategoryBreakdown data={overview.category_performance} />
      </div>

      {/* Regional Breakdown Table */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Globe2 className="h-4 w-4 text-indigo-600" />
            <h2 className="text-base font-semibold text-slate-900">Regional Sales Summary</h2>
          </div>
          <span className="text-xs text-slate-500">
            Source: <code className="font-mono">dw.vw_regional_sales</code>
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead>
              <tr className="text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-2.5 pr-4">Region</th>
                <th className="py-2.5 px-4 text-right">Orders</th>
                <th className="py-2.5 px-4 text-right">Customers</th>
                <th className="py-2.5 px-4 text-right">Net Revenue</th>
                <th className="py-2.5 px-4 text-right">Profit Margin</th>
                <th className="py-2.5 pl-4 text-right">Share %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {overview.regional_sales.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-slate-400">
                    No regional sales records loaded yet.
                  </td>
                </tr>
              ) : (
                overview.regional_sales.map((reg) => (
                  <tr key={reg.region} className="hover:bg-slate-50/80">
                    <td className="py-3 pr-4 font-medium text-slate-900">{reg.region}</td>
                    <td className="py-3 px-4 text-right tabular-nums text-slate-700">
                      {reg.total_orders.toLocaleString()}
                    </td>
                    <td className="py-3 px-4 text-right tabular-nums text-slate-700">
                      {reg.unique_customers.toLocaleString()}
                    </td>
                    <td className="py-3 px-4 text-right font-medium tabular-nums text-slate-900">
                      ${reg.net_revenue.toLocaleString("en-US", { maximumFractionDigits: 2 })}
                    </td>
                    <td className="py-3 px-4 text-right tabular-nums text-emerald-600 font-medium">
                      {(reg.profit_margin_pct ?? 0).toFixed(1)}%
                    </td>
                    <td className="py-3 pl-4 text-right tabular-nums text-slate-600">
                      {(reg.revenue_share_pct ?? 0).toFixed(1)}%
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

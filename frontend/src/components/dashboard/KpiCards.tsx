import React from "react";
import { DollarSign, PackageCheck, ShieldCheck, TrendingUp } from "lucide-react";
import type { KPISummary } from "../../types";

interface KpiCardsProps {
  kpis: KPISummary;
  reliabilityScorePct: number | null;
  qualityCheckCount?: number;
}

const currencyFmt = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});

const intFmt = new Intl.NumberFormat("en-US");

export const KpiCards: React.FC<KpiCardsProps> = ({
  kpis,
  reliabilityScorePct,
  qualityCheckCount = 0,
}) => {
  const cards = [
    {
      label: "Total Sales",
      value: currencyFmt.format(kpis.total_revenue || 0),
      subtext: `${intFmt.format(kpis.total_orders || 0)} completed orders`,
      icon: DollarSign,
      accent: "bg-indigo-50 text-indigo-600",
    },
    {
      label: "Profit Margin %",
      value: `${(kpis.profit_margin_pct || 0).toFixed(1)}%`,
      subtext: `${currencyFmt.format(kpis.total_profit || 0)} net profit`,
      icon: TrendingUp,
      accent: "bg-emerald-50 text-emerald-600",
    },
    {
      label: "Units Sold",
      value: intFmt.format(kpis.total_units_sold || 0),
      subtext: `Avg order value ${currencyFmt.format(kpis.avg_order_value || 0)}`,
      icon: PackageCheck,
      accent: "bg-cyan-50 text-cyan-600",
    },
    {
      label: "Data Reliability Score",
      value: reliabilityScorePct !== null ? `${reliabilityScorePct.toFixed(1)}%` : "N/A",
      subtext:
        qualityCheckCount > 0
          ? `Across ${qualityCheckCount} automated checks`
          : "Run ETL or audit to populate",
      icon: ShieldCheck,
      accent: "bg-violet-50 text-violet-600",
    },
  ];

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map((card) => {
        const Icon = card.icon;
        return (
          <div
            key={card.label}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-slate-300"
          >
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
                  {card.label}
                </p>
                <p className="mt-2 text-2xl font-bold tracking-tight text-slate-900 tabular-nums">
                  {card.value}
                </p>
              </div>
              <div className={`rounded-xl p-2.5 ${card.accent}`}>
                <Icon className="h-5 w-5" />
              </div>
            </div>
            <p className="mt-3 text-xs text-slate-500">{card.subtext}</p>
          </div>
        );
      })}
    </div>
  );
};

export type PageKey = "dashboard" | "quality" | "monitoring" | "knowledge";

export interface KPISummary {
  total_revenue: number;
  gross_revenue: number;
  total_profit: number;
  profit_margin_pct: number;
  total_orders: number;
  total_units_sold: number;
  avg_order_value: number;
  total_customers: number;
  active_products: number;
}

export interface MonthlySalesItem {
  year: number;
  month: number;
  month_name: string;
  month_short: string;
  year_month: string;
  total_orders: number;
  total_line_items: number;
  unique_customers: number;
  total_quantity: number;
  gross_revenue: number;
  total_discounts: number;
  total_tax: number;
  net_revenue: number;
  total_cost: number;
  total_profit: number;
  profit_margin_pct: number | null;
  avg_order_value: number | null;
  mom_growth_pct: number | null;
}

export interface CategoryPerformanceItem {
  category: string;
  product_count: number;
  brand_count: number;
  total_orders: number;
  total_quantity: number;
  gross_revenue: number;
  total_discounts: number;
  net_revenue: number;
  total_cost: number;
  total_profit: number;
  profit_margin_pct: number | null;
  avg_unit_price: number | null;
  revenue_share_pct: number | null;
  revenue_rank: number;
}

export interface RegionalSalesItem {
  region: string;
  country_count: number;
  unique_customers: number;
  total_orders: number;
  total_quantity: number;
  gross_revenue: number;
  total_discounts: number;
  net_revenue: number;
  total_cost: number;
  total_profit: number;
  profit_margin_pct: number | null;
  avg_order_value: number | null;
  revenue_share_pct: number | null;
  revenue_rank: number;
}

export interface AnalyticsOverviewResponse {
  kpis: KPISummary;
  monthly_sales: MonthlySalesItem[];
  category_performance: CategoryPerformanceItem[];
  regional_sales: RegionalSalesItem[];
}

export interface PipelineRunItem {
  run_id: number;
  pipeline_name: string;
  dag_id: string | null;
  task_id: string | null;
  execution_id: string | null;
  status: "pending" | "running" | "success" | "failed" | "partial_success" | "cancelled" | string;
  trigger_type: string;
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number | null;
  records_extracted: number;
  records_transformed: number;
  records_loaded: number;
  records_rejected: number;
  error_message: string | null;
  metadata: Record<string, unknown>;
}

export interface PipelineMonitoringSummary {
  total_runs: number;
  successful_runs: number;
  failed_runs: number;
  partial_success_runs: number;
  success_rate_pct: number;
  avg_duration_seconds: number;
  total_records_loaded: number;
  total_records_rejected: number;
  latest_status: string | null;
}

export interface PipelineRunsResponse {
  summary: PipelineMonitoringSummary;
  runs: PipelineRunItem[];
}

export interface DataQualityLogItem {
  log_id: number;
  run_id: number | null;
  schema_name: string;
  table_name: string;
  rule_name: string;
  rule_type: string;
  severity: "info" | "warning" | "error" | "critical" | string;
  status: "passed" | "failed" | "warned" | string;
  records_checked: number;
  records_failed: number;
  failure_rate: number;
  sample_failures: Record<string, unknown>[];
  details: string | null;
  checked_at: string | null;
}

export interface DataQualitySummary {
  total_checks: number;
  passed_checks: number;
  warned_checks: number;
  failed_checks: number;
  pass_rate_pct: number;
  total_records_checked: number;
  total_records_failed: number;
}

export interface DataQualityResponse {
  summary: DataQualitySummary;
  logs: DataQualityLogItem[];
}

export interface ChartSeriesItem {
  key: string;
  label: string;
}

export interface ChartConfig {
  chart_type: "line" | "bar" | "pie" | "kpi" | "table" | string;
  title: string;
  x_key: string | null;
  y_keys: string[];
  series: ChartSeriesItem[];
  data: Record<string, unknown>[];
}

export interface NL2SQLResponse {
  sql_query: string;
  rows: Record<string, unknown>[];
  chart_config: ChartConfig;
  summary: string;
}

export interface NL2SQLSchemaInfo {
  allowed_relations: string[];
  sample_questions: string[];
}

export interface RAGSourceCitation {
  filename: string;
  page_number: number;
  chunk_index: number;
  similarity: number;
  excerpt: string;
}

export interface RAGQueryResponse {
  answer: string;
  citations: RAGSourceCitation[];
  chunks_retrieved: number;
}

export interface RAGIngestResponse {
  document_id: string;
  filename: string;
  document_type: string;
  chunks_stored: number;
  pages_processed: number;
  status: string;
}

export interface DocumentSummary {
  document_id: string;
  document_name: string;
  document_type: string;
  chunk_count: number;
  created_at: string | null;
}

export interface HealthResponse {
  status: string;
  database: string;
}

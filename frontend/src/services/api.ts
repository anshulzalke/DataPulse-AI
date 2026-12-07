import axios from "axios";
import type {
  AnalyticsOverviewResponse,
  CategoryPerformanceItem,
  DataQualityResponse,
  DocumentSummary,
  HealthResponse,
  KPISummary,
  MonthlySalesItem,
  NL2SQLResponse,
  NL2SQLSchemaInfo,
  PipelineRunsResponse,
  RAGIngestResponse,
  RAGQueryResponse,
  RegionalSalesItem,
} from "../types";

const baseURL = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export const apiClient = axios.create({
  baseURL,
  timeout: 30000,
  headers: {
    "Content-Type": "application/json",
  },
});

export function extractApiError(err: unknown, fallback = "Request failed"): string {
  if (axios.isAxiosError(err)) {
    const detail = (err.response?.data as { detail?: string } | undefined)?.detail;
    return detail || err.message || fallback;
  }
  if (err instanceof Error) {
    return err.message;
  }
  return fallback;
}

export const analyticsApi = {
  getOverview: async (): Promise<AnalyticsOverviewResponse> => {
    const { data } = await apiClient.get<AnalyticsOverviewResponse>("/analytics/overview");
    return data;
  },
  getKpis: async (): Promise<KPISummary> => {
    const { data } = await apiClient.get<KPISummary>("/analytics/kpis");
    return data;
  },
  getMonthlySales: async (year?: number): Promise<MonthlySalesItem[]> => {
    const { data } = await apiClient.get<MonthlySalesItem[]>("/analytics/monthly-sales", {
      params: year ? { year } : undefined,
    });
    return data;
  },
  getCategoryPerformance: async (): Promise<CategoryPerformanceItem[]> => {
    const { data } = await apiClient.get<CategoryPerformanceItem[]>(
      "/analytics/category-performance"
    );
    return data;
  },
  getRegionalSales: async (): Promise<RegionalSalesItem[]> => {
    const { data } = await apiClient.get<RegionalSalesItem[]>("/analytics/regional-sales");
    return data;
  },
};

export const monitoringApi = {
  getPipelines: async (params?: {
    limit?: number;
    status?: string;
  }): Promise<PipelineRunsResponse> => {
    const { data } = await apiClient.get<PipelineRunsResponse>("/monitoring/pipelines", {
      params,
    });
    return data;
  },
  getQualityLogs: async (params?: {
    limit?: number;
    status?: string;
    table_name?: string;
  }): Promise<DataQualityResponse> => {
    const { data } = await apiClient.get<DataQualityResponse>("/monitoring/quality", {
      params,
    });
    return data;
  },
  getHealth: async (): Promise<HealthResponse> => {
    const { data } = await apiClient.get<HealthResponse>("/monitoring/health");
    return data;
  },
};

export const nl2sqlApi = {
  query: async (question: string): Promise<NL2SQLResponse> => {
    const { data } = await apiClient.post<NL2SQLResponse>("/nl2sql/query", { question });
    return data;
  },
  getSchema: async (): Promise<NL2SQLSchemaInfo> => {
    const { data } = await apiClient.get<NL2SQLSchemaInfo>("/nl2sql/schema");
    return data;
  },
};

export const ragApi = {
  ingestDocument: async (file: File): Promise<RAGIngestResponse> => {
    const formData = new FormData();
    formData.append("file", file);
    const { data } = await apiClient.post<RAGIngestResponse>("/rag/ingest", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 60000,
    });
    return data;
  },
  query: async (question: string, top_k = 4): Promise<RAGQueryResponse> => {
    const { data } = await apiClient.post<RAGQueryResponse>("/rag/query", { question, top_k });
    return data;
  },
  listDocuments: async (): Promise<DocumentSummary[]> => {
    const { data } = await apiClient.get<DocumentSummary[]>("/rag/documents");
    return data;
  },
  deleteDocument: async (documentId: string): Promise<void> => {
    await apiClient.delete(`/rag/documents/${encodeURIComponent(documentId)}`);
  },
};

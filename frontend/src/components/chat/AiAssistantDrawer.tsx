import React, { useState } from "react";
import {
  BookOpen,
  Database,
  Loader2,
  Send,
  Sparkles,
  X,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { extractApiError, nl2sqlApi, ragApi } from "../../services/api";
import type { ChartConfig, NL2SQLResponse, RAGQueryResponse } from "../../types";
import { SourceCitationCard } from "./SourceCitationCard";
import { SqlPreviewBadge } from "./SqlPreviewBadge";

interface AiAssistantDrawerProps {
  isOpen: boolean;
  onClose: () => void;
}

type CopilotMode = "nl2sql" | "rag";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  mode: CopilotMode;
  text: string;
  nl2sql?: NL2SQLResponse;
  rag?: RAGQueryResponse;
  error?: string;
}

const CHART_COLORS = ["#4f46e5", "#06b6d4", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899"];

const NL2SQL_SUGGESTIONS = [
  "Show monthly net revenue and MoM growth trend",
  "Which product categories have the highest profit margin?",
  "Break down regional sales revenue and average order value",
  "What are the top 10 best selling products by net revenue?",
];

const RAG_SUGGESTIONS = [
  "Summarize the main findings in our indexed reports",
  "What revenue drivers or risks are documented?",
];

const InlineResultChart: React.FC<{ config: ChartConfig }> = ({ config }) => {
  if (!config.data || config.data.length === 0) return null;

  if (config.chart_type === "kpi") {
    const row = config.data[0];
    return (
      <div className="mt-3 grid grid-cols-2 gap-2">
        {config.y_keys.slice(0, 4).map((key) => (
          <div key={key} className="rounded-lg border border-slate-200 bg-white p-2.5">
            <div className="text-[10px] font-semibold uppercase text-slate-500">
              {key.replace(/_/g, " ")}
            </div>
            <div className="mt-1 text-sm font-bold text-slate-900 tabular-nums">
              {typeof row[key] === "number"
                ? Number(row[key]).toLocaleString("en-US", { maximumFractionDigits: 2 })
                : String(row[key] ?? "—")}
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (config.chart_type === "line" && config.x_key && config.y_keys.length > 0) {
    return (
      <div className="mt-3 rounded-lg border border-slate-200 bg-white p-3">
        <div className="mb-2 text-[11px] font-semibold text-slate-700">{config.title}</div>
        <div className="h-44 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={config.data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey={config.x_key} tick={{ fontSize: 10, fill: "#64748b" }} />
              <YAxis tick={{ fontSize: 10, fill: "#64748b" }} width={52} />
              <Tooltip />
              {config.y_keys.slice(0, 2).map((key, idx) => (
                <Line
                  key={key}
                  type="monotone"
                  dataKey={key}
                  stroke={CHART_COLORS[idx % CHART_COLORS.length]}
                  strokeWidth={2}
                  dot={{ r: 2 }}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    );
  }

  if (config.chart_type === "pie" && config.x_key && config.y_keys.length > 0) {
    const metricKey = config.y_keys[0];
    return (
      <div className="mt-3 rounded-lg border border-slate-200 bg-white p-3">
        <div className="mb-2 text-[11px] font-semibold text-slate-700">{config.title}</div>
        <div className="h-44 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={config.data}
                dataKey={metricKey}
                nameKey={config.x_key}
                cx="50%"
                cy="50%"
                innerRadius={32}
                outerRadius={60}
              >
                {config.data.map((_, idx) => (
                  <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>
    );
  }

  if (config.chart_type === "bar" && config.x_key && config.y_keys.length > 0) {
    return (
      <div className="mt-3 rounded-lg border border-slate-200 bg-white p-3">
        <div className="mb-2 text-[11px] font-semibold text-slate-700">{config.title}</div>
        <div className="h-44 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={config.data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis dataKey={config.x_key} tick={{ fontSize: 10, fill: "#64748b" }} />
              <YAxis tick={{ fontSize: 10, fill: "#64748b" }} width={52} />
              <Tooltip />
              {config.y_keys.slice(0, 2).map((key, idx) => (
                <Bar
                  key={key}
                  dataKey={key}
                  fill={CHART_COLORS[idx % CHART_COLORS.length]}
                  radius={[4, 4, 0, 0]}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    );
  }

  // Fallback compact table preview
  const cols = Object.keys(config.data[0] || {}).slice(0, 4);
  return (
    <div className="mt-3 overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table className="min-w-full divide-y divide-slate-200 text-[11px]">
        <thead className="bg-slate-50">
          <tr>
            {cols.map((c) => (
              <th key={c} className="px-2.5 py-1.5 text-left font-semibold text-slate-600">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {config.data.slice(0, 5).map((r, i) => (
            <tr key={i}>
              {cols.map((c) => (
                <td key={c} className="px-2.5 py-1.5 text-slate-700">
                  {String(r[c] ?? "—")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

export const AiAssistantDrawer: React.FC<AiAssistantDrawerProps> = ({ isOpen, onClose }) => {
  const [mode, setMode] = useState<CopilotMode>("nl2sql");
  const [input, setInput] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  if (!isOpen) return null;

  const submitPrompt = async (promptText: string) => {
    const trimmed = promptText.trim();
    if (!trimmed || loading) return;

    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      mode,
      text: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      if (mode === "nl2sql") {
        const res = await nl2sqlApi.query(trimmed);
        setMessages((prev) => [
          ...prev,
          {
            id: `assistant-${Date.now()}`,
            role: "assistant",
            mode: "nl2sql",
            text: res.summary,
            nl2sql: res,
          },
        ]);
      } else {
        const res = await ragApi.query(trimmed, 4);
        setMessages((prev) => [
          ...prev,
          {
            id: `assistant-${Date.now()}`,
            role: "assistant",
            mode: "rag",
            text: res.answer,
            rag: res,
          },
        ]);
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          mode,
          text: "Unable to complete your request.",
          error: extractApiError(err, "Request failed"),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void submitPrompt(input);
  };

  const suggestions = mode === "nl2sql" ? NL2SQL_SUGGESTIONS : RAG_SUGGESTIONS;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/40 backdrop-blur-xs">
      <div className="flex h-full w-full max-w-xl flex-col bg-white shadow-2xl border-l border-slate-200">
        {/* Drawer Header */}
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">DataPulse AI Copilot</h2>
              <p className="text-[11px] text-slate-500">
                Read-only Warehouse NL2SQL &amp; pgvector Document Q&amp;A
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close AI Copilot"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Mode Switcher */}
        <div className="border-b border-slate-200 bg-slate-50 px-5 py-2.5">
          <div className="grid grid-cols-2 gap-2 rounded-lg bg-slate-200/70 p-1">
            <button
              type="button"
              onClick={() => setMode("nl2sql")}
              className={`flex items-center justify-center gap-1.5 rounded-md py-1.5 text-xs font-semibold transition ${
                mode === "nl2sql"
                  ? "bg-white text-indigo-700 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Database className="h-3.5 w-3.5" />
              Data Chat (NL2SQL)
            </button>
            <button
              type="button"
              onClick={() => setMode("rag")}
              className={`flex items-center justify-center gap-1.5 rounded-md py-1.5 text-xs font-semibold transition ${
                mode === "rag"
                  ? "bg-white text-indigo-700 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <BookOpen className="h-3.5 w-3.5" />
              Document Q&amp;A (RAG)
            </button>
          </div>
        </div>

        {/* Chat History */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.length === 0 ? (
            <div className="space-y-4 pt-4">
              <div className="rounded-xl border border-indigo-100 bg-indigo-50/50 p-4 text-xs text-slate-700">
                {mode === "nl2sql" ? (
                  <>
                    <p className="font-semibold text-indigo-900">Ask about warehouse metrics</p>
                    <p className="mt-1 text-slate-600">
                      Questions are translated into validated read-only{" "}
                      <code className="font-mono">SELECT</code> queries against{" "}
                      <code className="font-mono">dw.*</code> tables and views, with automatic charts.
                    </p>
                  </>
                ) : (
                  <>
                    <p className="font-semibold text-indigo-900">Search indexed knowledge base</p>
                    <p className="mt-1 text-slate-600">
                      Retrieves top semantic matches from{" "}
                      <code className="font-mono">ops.document_chunks</code> and cites{" "}
                      <code className="font-mono">[filename, page_number]</code>.
                    </p>
                  </>
                )}
              </div>

              <div>
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Try a question
                </p>
                <div className="flex flex-wrap gap-2">
                  {suggestions.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => void submitPrompt(q)}
                      className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-left text-xs text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50/40"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex flex-col ${
                  msg.role === "user" ? "items-end" : "items-start"
                }`}
              >
                <div
                  className={`max-w-[92%] rounded-2xl px-4 py-3 text-xs leading-relaxed ${
                    msg.role === "user"
                      ? "bg-indigo-600 text-white"
                      : msg.error
                      ? "border border-rose-200 bg-rose-50 text-rose-800 w-full"
                      : "border border-slate-200 bg-slate-50 text-slate-800 w-full"
                  }`}
                >
                  <p className="whitespace-pre-wrap">{msg.error || msg.text}</p>

                  {msg.nl2sql && (
                    <>
                      <SqlPreviewBadge
                        sqlQuery={msg.nl2sql.sql_query}
                        rowCount={msg.nl2sql.rows.length}
                      />
                      <InlineResultChart config={msg.nl2sql.chart_config} />
                    </>
                  )}

                  {msg.rag && msg.rag.citations.length > 0 && (
                    <div className="mt-3 space-y-2">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                        Source Citations ({msg.rag.chunks_retrieved})
                      </p>
                      {msg.rag.citations.map((cit, i) => (
                        <SourceCitationCard
                          key={`${cit.filename}-${cit.chunk_index}-${i}`}
                          citation={cit}
                        />
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))
          )}

          {loading && (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
              <span>
                {mode === "nl2sql"
                  ? "Generating & executing read-only SQL..."
                  : "Searching pgvector knowledge base..."}
              </span>
            </div>
          )}
        </div>

        {/* Input Form */}
        <form onSubmit={handleSubmit} className="border-t border-slate-200 bg-white p-4">
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={
                mode === "nl2sql"
                  ? "Ask a business question about dw.* sales..."
                  : "Ask a question about uploaded documents..."
              }
              className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2.5 text-xs text-slate-900 placeholder-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="inline-flex items-center justify-center rounded-xl bg-indigo-600 p-2.5 text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-50"
              aria-label="Send message"
            >
              <Send className="h-4 w-4" />
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

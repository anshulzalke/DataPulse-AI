import React, { useState } from "react";
import { Check, ChevronDown, ChevronRight, Code2, Copy, Lock } from "lucide-react";

interface SqlPreviewBadgeProps {
  sqlQuery: string;
  rowCount?: number;
}

export const SqlPreviewBadge: React.FC<SqlPreviewBadgeProps> = ({ sqlQuery, rowCount }) => {
  const [expanded, setExpanded] = useState<boolean>(false);
  const [copied, setCopied] = useState<boolean>(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(sqlQuery);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API may be unavailable in restricted contexts
    }
  };

  return (
    <div className="mt-2.5 rounded-lg border border-slate-200 bg-slate-50 overflow-hidden">
      <div className="flex items-center justify-between px-3 py-1.5">
        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          className="inline-flex items-center gap-1.5 text-[11px] font-medium text-slate-700 hover:text-indigo-600"
        >
          {expanded ? (
            <ChevronDown className="h-3.5 w-3.5 text-slate-500" />
          ) : (
            <ChevronRight className="h-3.5 w-3.5 text-slate-500" />
          )}
          <Code2 className="h-3.5 w-3.5 text-indigo-600" />
          <span>Generated SQL</span>
          <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700">
            <Lock className="h-2.5 w-2.5" />
            Read-Only dw.*
          </span>
          {typeof rowCount === "number" && (
            <span className="text-[10px] text-slate-500">({rowCount} rows)</span>
          )}
        </button>

        <button
          type="button"
          onClick={() => void handleCopy()}
          className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-medium text-slate-500 hover:bg-slate-200/70 hover:text-slate-800"
        >
          {copied ? <Check className="h-3 w-3 text-emerald-600" /> : <Copy className="h-3 w-3" />}
          {copied ? "Copied" : "Copy"}
        </button>
      </div>

      {expanded && (
        <pre className="overflow-x-auto border-t border-slate-200 bg-slate-900 p-3 font-mono text-[11px] leading-relaxed text-cyan-200">
          <code>{sqlQuery}</code>
        </pre>
      )}
    </div>
  );
};

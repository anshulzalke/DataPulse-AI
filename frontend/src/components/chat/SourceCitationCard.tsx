import React from "react";
import { FileText } from "lucide-react";
import type { RAGSourceCitation } from "../../types";

interface SourceCitationCardProps {
  citation: RAGSourceCitation;
}

export const SourceCitationCard: React.FC<SourceCitationCardProps> = ({ citation }) => {
  const similarityPct = Math.max(0, Math.min(100, Math.round(citation.similarity * 100)));

  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50/80 p-3 text-xs">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-semibold text-slate-800 min-w-0">
          <FileText className="h-3.5 w-3.5 shrink-0 text-indigo-600" />
          <span className="truncate">
            [{citation.filename}, page {citation.page_number}]
          </span>
        </div>
        <span className="shrink-0 rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-700">
          {similarityPct}% match
        </span>
      </div>
      <p className="mt-1.5 line-clamp-3 text-[11px] leading-relaxed text-slate-600">
        {citation.excerpt}
      </p>
    </div>
  );
};

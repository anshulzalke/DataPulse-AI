import React, { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, CheckCircle2, FileText, Trash2, UploadCloud } from "lucide-react";
import { extractApiError, ragApi } from "../services/api";
import type { DocumentSummary } from "../types";

interface KnowledgeBasePageProps {
  refreshSignal: number;
}

export const KnowledgeBasePage: React.FC<KnowledgeBasePageProps> = ({ refreshSignal }) => {
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [uploading, setUploading] = useState<boolean>(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadDocuments = useCallback(async () => {
    setError(null);
    try {
      const docs = await ragApi.listDocuments();
      setDocuments(docs);
    } catch (err) {
      setError(extractApiError(err, "Failed to load indexed documents."));
    }
  }, []);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments, refreshSignal]);

  const handleFileChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setError(null);
    setStatusMessage(null);
    try {
      const res = await ragApi.ingestDocument(file);
      setStatusMessage(
        `Indexed "${res.filename}" (${res.chunks_stored} chunks across ${res.pages_processed} page(s)).`
      );
      await loadDocuments();
    } catch (err) {
      setError(extractApiError(err, "Document upload failed."));
    } finally {
      setUploading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  };

  const handleDelete = async (docId: string, docName: string) => {
    setError(null);
    try {
      await ragApi.deleteDocument(docId);
      setStatusMessage(`Removed "${docName}" from knowledge base.`);
      await loadDocuments();
    } catch (err) {
      setError(extractApiError(err, "Failed to delete document."));
    }
  };

  return (
    <div className="space-y-6">
      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      {statusMessage && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
          <span>{statusMessage}</span>
        </div>
      )}

      {/* Upload Dropzone Card */}
      <div className="rounded-xl border border-dashed border-indigo-300 bg-white p-8 text-center shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
          <UploadCloud className="h-6 w-6" />
        </div>
        <h2 className="mt-3 text-base font-semibold text-slate-900">
          Ingest Business or Technical Documents
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          Supports <code className="font-mono">.pdf</code>, <code className="font-mono">.txt</code>, and{" "}
          <code className="font-mono">.md</code>. Text is chunked, embedded (1536-dim), and indexed in{" "}
          <code className="font-mono">ops.document_chunks</code>.
        </p>

        <div className="mt-5">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.txt,.md"
            onChange={(e) => void handleFileChange(e)}
            className="hidden"
            id="rag-file-upload"
          />
          <label
            htmlFor="rag-file-upload"
            className={`inline-flex cursor-pointer items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-700 ${
              uploading ? "pointer-events-none opacity-60" : ""
            }`}
          >
            <UploadCloud className="h-4 w-4" />
            {uploading ? "Indexing Document..." : "Choose File to Index"}
          </label>
        </div>
      </div>

      {/* Indexed Documents Table */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Indexed Knowledge Documents</h2>
            <p className="text-xs text-slate-500">
              Queryable in the AI Copilot &ldquo;Document Q&amp;A&rdquo; tab with page citations
            </p>
          </div>
          <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
            {documents.length} document(s)
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead>
              <tr className="text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-2.5 pr-4">Document</th>
                <th className="py-2.5 px-3">Type</th>
                <th className="py-2.5 px-3 text-right">Chunks</th>
                <th className="py-2.5 px-3">Indexed At</th>
                <th className="py-2.5 pl-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {documents.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-10 text-center text-slate-400">
                    No documents indexed yet. Upload a PDF, TXT, or Markdown file above.
                  </td>
                </tr>
              ) : (
                documents.map((doc) => (
                  <tr key={doc.document_id} className="hover:bg-slate-50/70">
                    <td className="py-3 pr-4">
                      <div className="flex items-center gap-2.5">
                        <FileText className="h-4 w-4 shrink-0 text-indigo-600" />
                        <div>
                          <div className="font-medium text-slate-900">{doc.document_name}</div>
                          <div className="font-mono text-[11px] text-slate-400">
                            {doc.document_id}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-3">
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium uppercase text-slate-700">
                        {doc.document_type}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-right tabular-nums font-medium text-slate-800">
                      {doc.chunk_count}
                    </td>
                    <td className="py-3 px-3 text-xs text-slate-500">
                      {doc.created_at ? new Date(doc.created_at).toLocaleString() : "—"}
                    </td>
                    <td className="py-3 pl-3 text-right">
                      <button
                        type="button"
                        onClick={() => void handleDelete(doc.document_id, doc.document_name)}
                        className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Remove
                      </button>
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

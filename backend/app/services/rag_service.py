"""RAG document ingestion and pgvector question-answering service."""

from __future__ import annotations

import hashlib
import io
import json
import math
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings

EMBEDDING_DIM = 1536
SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}


def _fallback_embedding(text_value: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Deterministic L2-normalized 1536-dim hash embedding when OpenAI API is unavailable."""
    vec = [0.0] * dim
    normalized = (text_value or "").lower().strip()
    if not normalized:
        return vec

    tokens = normalized.split()
    grams = list(tokens)
    for token in tokens:
        if len(token) >= 3:
            for i in range(len(token) - 2):
                grams.append(token[i : i + 3])

    for gram in grams:
        digest = hashlib.sha256(gram.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [round(x / norm, 6) for x in vec]
    return vec


def _vector_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{float(v):.6f}" for v in vec) + "]"


def _chunk_text(text_value: str, chunk_size: int = 800, chunk_overlap: int = 150) -> list[str]:
    clean = " ".join((text_value or "").split())
    if not clean:
        return []
    if len(clean) <= chunk_size:
        return [clean]

    chunks: list[str] = []
    start = 0
    step = max(chunk_size - chunk_overlap, 1)
    while start < len(clean):
        end = min(start + chunk_size, len(clean))
        if end < len(clean):
            space_idx = clean.rfind(" ", start + step // 2, end)
            if space_idx > start:
                end = space_idx
        piece = clean[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(clean):
            break
        start = max(end - chunk_overlap, start + 1)
    return chunks


class RAGService:
    """Ingests PDF/TXT/MD files into ops.document_chunks and answers with [filename, page_number] citations."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self.settings.has_valid_openai_key:
            try:
                from langchain_openai import OpenAIEmbeddings

                embedder = OpenAIEmbeddings(
                    model=self.settings.openai_embedding_model,
                    api_key=self.settings.openai_api_key,
                )
                return embedder.embed_documents(texts)
            except Exception:  # noqa: BLE001
                pass
        return [_fallback_embedding(t) for t in texts]

    def _embed_query(self, question: str) -> list[float]:
        if self.settings.has_valid_openai_key:
            try:
                from langchain_openai import OpenAIEmbeddings

                embedder = OpenAIEmbeddings(
                    model=self.settings.openai_embedding_model,
                    api_key=self.settings.openai_api_key,
                )
                return embedder.embed_query(question)
            except Exception:  # noqa: BLE001
                pass
        return _fallback_embedding(question)

    @staticmethod
    def _extract_pages(filename: str, content_bytes: bytes) -> tuple[str, list[tuple[int, str]]]:
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file type '{ext}'. Allowed extensions: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            )

        if ext == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError as exc:
                raise RuntimeError("pypdf package is required to parse PDF documents") from exc

            reader = PdfReader(io.BytesIO(content_bytes))
            pages: list[tuple[int, str]] = []
            for idx, page in enumerate(reader.pages, start=1):
                extracted = (page.extract_text() or "").strip()
                if extracted:
                    pages.append((idx, extracted))
            return "pdf", pages

        decoded = content_bytes.decode("utf-8", errors="replace").strip()
        doc_type = "markdown" if ext == ".md" else "text"
        return doc_type, ([(1, decoded)] if decoded else [])

    def ingest_document(
        self,
        db: Session,
        *,
        filename: str,
        content_bytes: bytes,
    ) -> dict[str, Any]:
        """Parse, chunk, embed, and store document chunks in ops.document_chunks."""
        safe_name = Path(filename).name
        doc_type, pages = self._extract_pages(safe_name, content_bytes)
        if not pages:
            raise ValueError(f"No readable text content found in '{safe_name}'.")

        content_hash = hashlib.sha256(safe_name.encode("utf-8") + content_bytes).hexdigest()[:12]
        document_id = f"{Path(safe_name).stem[:48]}_{content_hash}"

        # Save raw copy to data/docs for traceability
        self.settings.docs_dir.mkdir(parents=True, exist_ok=True)
        saved_path = self.settings.docs_dir / safe_name
        saved_path.write_bytes(content_bytes)

        chunk_records: list[dict[str, Any]] = []
        chunk_idx = 0
        for page_num, page_text in pages:
            for piece in _chunk_text(page_text):
                chunk_records.append(
                    {
                        "document_id": document_id,
                        "document_name": safe_name,
                        "source_path": str(saved_path),
                        "document_type": doc_type,
                        "chunk_index": chunk_idx,
                        "content": piece,
                        "token_count": max(len(piece.split()), 1),
                        "page_number": page_num,
                    }
                )
                chunk_idx += 1

        embeddings = self._embed_texts([c["content"] for c in chunk_records])

        insert_sql = text(
            """
            INSERT INTO ops.document_chunks (
                document_id, document_name, source_path, document_type,
                chunk_index, content, token_count, embedding, metadata
            ) VALUES (
                :document_id, :document_name, :source_path, :document_type,
                :chunk_index, :content, :token_count,
                CAST(:embedding AS vector), CAST(:metadata AS jsonb)
            )
            ON CONFLICT ON CONSTRAINT uq_document_chunks_doc_idx DO UPDATE SET
                document_name = EXCLUDED.document_name,
                source_path   = EXCLUDED.source_path,
                content       = EXCLUDED.content,
                token_count   = EXCLUDED.token_count,
                embedding     = EXCLUDED.embedding,
                metadata      = EXCLUDED.metadata,
                updated_at    = NOW()
            """
        )

        for record, emb in zip(chunk_records, embeddings):
            meta = {
                "filename": safe_name,
                "page_number": record["page_number"],
                "document_type": doc_type,
            }
            db.execute(
                insert_sql,
                {
                    "document_id": record["document_id"],
                    "document_name": record["document_name"],
                    "source_path": record["source_path"],
                    "document_type": record["document_type"],
                    "chunk_index": record["chunk_index"],
                    "content": record["content"],
                    "token_count": record["token_count"],
                    "embedding": _vector_literal(emb),
                    "metadata": json.dumps(meta),
                },
            )
        db.commit()

        return {
            "document_id": document_id,
            "filename": safe_name,
            "document_type": doc_type,
            "chunks_stored": len(chunk_records),
            "pages_processed": len(pages),
            "status": "ingested",
        }

    def query(self, db: Session, *, question: str, top_k: int = 4) -> dict[str, Any]:
        """Retrieve relevant chunks via pgvector cosine similarity and cite [filename, page_number]."""
        q_emb = self._embed_query(question)
        q_vec = _vector_literal(q_emb)

        search_sql = text(
            """
            SELECT
                document_id,
                document_name,
                chunk_index,
                content,
                metadata,
                1 - (embedding <=> CAST(:q_vec AS vector)) AS similarity
            FROM ops.document_chunks
            WHERE embedding IS NOT NULL
            ORDER BY embedding <=> CAST(:q_vec AS vector)
            LIMIT :top_k
            """
        )
        rows = db.execute(search_sql, {"q_vec": q_vec, "top_k": top_k}).fetchall()

        if not rows:
            return {
                "answer": "No relevant documents have been indexed in the knowledge base yet. Upload a PDF, TXT, or Markdown file first.",
                "citations": [],
                "chunks_retrieved": 0,
            }

        citations: list[dict[str, Any]] = []
        context_blocks: list[str] = []
        for row in rows:
            doc_name = str(row[1])
            chunk_idx = int(row[2])
            content = str(row[3])
            meta = row[4] if isinstance(row[4], dict) else (json.loads(row[4]) if row[4] else {})
            page_num = int(meta.get("page_number", 1))
            filename = str(meta.get("filename") or doc_name)
            similarity = round(float(row[5] or 0.0), 4)

            citations.append(
                {
                    "filename": filename,
                    "page_number": page_num,
                    "chunk_index": chunk_idx,
                    "similarity": similarity,
                    "excerpt": content[:240] + ("..." if len(content) > 240 else ""),
                }
            )
            context_blocks.append(f"[{filename}, page {page_num}]\n{content}")

        answer = self._synthesize_answer(question, context_blocks, citations)
        return {
            "answer": answer,
            "citations": citations,
            "chunks_retrieved": len(citations),
        }

    def _synthesize_answer(
        self,
        question: str,
        context_blocks: list[str],
        citations: list[dict[str, Any]],
    ) -> str:
        if self.settings.has_valid_openai_key:
            try:
                from langchain_openai import ChatOpenAI

                llm = ChatOpenAI(
                    model=self.settings.openai_model,
                    api_key=self.settings.openai_api_key,
                    temperature=0.1,
                )
                joined_context = "\n\n---\n\n".join(context_blocks)
                resp = llm.invoke(
                    [
                        (
                            "system",
                            "Answer the user's question using ONLY the provided document excerpts. "
                            "Include inline source citations formatted strictly as [filename, page_number] (e.g., [q4_report.pdf, 3]).",
                        ),
                        (
                            "human",
                            f"Question: {question}\n\nDocument Excerpts:\n{joined_context}",
                        ),
                    ]
                )
                if resp.content:
                    return str(resp.content).strip()
            except Exception:  # noqa: BLE001
                pass

        # Extractive grounded fallback citing [filename, page_number]
        top_cit = citations[0]
        cite_tags = ", ".join(
            f"[{c['filename']}, {c['page_number']}]" for c in citations[:3]
        )
        return (
            f"Based on the indexed knowledge base ({cite_tags}): "
            f"{top_cit['excerpt']} [{top_cit['filename']}, {top_cit['page_number']}]"
        )

    def list_documents(self, db: Session) -> list[dict[str, Any]]:
        """List all indexed documents grouped from ops.document_chunks."""
        sql = text(
            """
            SELECT
                document_id,
                document_name,
                document_type,
                COUNT(*) AS chunk_count,
                MIN(created_at) AS created_at
            FROM ops.document_chunks
            GROUP BY document_id, document_name, document_type
            ORDER BY MIN(created_at) DESC
            """
        )
        rows = db.execute(sql).fetchall()
        return [
            {
                "document_id": str(r[0]),
                "document_name": str(r[1]),
                "document_type": str(r[2]),
                "chunk_count": int(r[3]),
                "created_at": r[4].isoformat() if r[4] else None,
            }
            for r in rows
        ]

    def delete_document(self, db: Session, document_id: str) -> int:
        """Delete all chunks belonging to document_id."""
        res = db.execute(
            text("DELETE FROM ops.document_chunks WHERE document_id = :doc_id"),
            {"doc_id": document_id},
        )
        db.commit()
        return int(res.rowcount or 0)

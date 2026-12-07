"""RAG Knowledge Base document ingestion and Q&A endpoints."""

from __future__ import annotations

import importlib.util
from email.parser import BytesParser
from email.policy import default as email_default_policy

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.schemas.chat import (
    DocumentSummary,
    RAGIngestResponse,
    RAGQueryRequest,
    RAGQueryResponse,
)
from backend.app.services.rag_service import RAGService

router = APIRouter(prefix="/rag", tags=["RAG Knowledge Base"])
rag_service = RAGService()

_HAS_MULTIPART = bool(
    importlib.util.find_spec("python_multipart") or importlib.util.find_spec("multipart")
)


def _ingest_bytes(db: Session, filename: str | None, content_bytes: bytes) -> dict:
    if not filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a valid filename.",
        )
    if not content_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    try:
        return rag_service.ingest_document(
            db,
            filename=filename,
            content_bytes=content_bytes,
        )
    except ValueError as val_exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_exc),
        ) from val_exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document ingestion failed: {exc}",
        ) from exc


if _HAS_MULTIPART:

    @router.post("/ingest", response_model=RAGIngestResponse, status_code=status.HTTP_201_CREATED)
    async def ingest_document(
        file: UploadFile = File(...),
        db: Session = Depends(get_db),
    ) -> dict:
        """Ingest a PDF, TXT, or Markdown document into ops.document_chunks."""
        content_bytes = await file.read()
        return _ingest_bytes(db, file.filename, content_bytes)

else:  # pragma: no cover - fallback when python-multipart is absent in local test env

    @router.post("/ingest", response_model=RAGIngestResponse, status_code=status.HTTP_201_CREATED)
    async def ingest_document_fallback(
        request: Request,
        db: Session = Depends(get_db),
    ) -> dict:
        """Stdlib multipart parser fallback when python-multipart is not installed."""
        content_type = request.headers.get("content-type", "")
        raw_body = await request.body()
        msg = BytesParser(policy=email_default_policy).parsebytes(
            f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + raw_body
        )
        for part in msg.iter_parts():
            filename = part.get_filename()
            if filename:
                payload = part.get_payload(decode=True) or b""
                return _ingest_bytes(db, filename, payload)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No uploaded file found in multipart request.",
        )


@router.post("/query", response_model=RAGQueryResponse)
def query_knowledge_base(
    payload: RAGQueryRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Query indexed documents via pgvector and return grounded answers with citations."""
    try:
        return rag_service.query(db, question=payload.question, top_k=payload.top_k)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"RAG query failed: {exc}",
        ) from exc


@router.get("/documents", response_model=list[DocumentSummary])
def list_documents(db: Session = Depends(get_db)) -> list[dict]:
    """List documents currently stored in ops.document_chunks."""
    return rag_service.list_documents(db)


@router.delete("/documents/{document_id}")
def delete_document(document_id: str, db: Session = Depends(get_db)) -> dict:
    """Delete all indexed chunks for the given document_id."""
    deleted = rag_service.delete_document(db, document_id)
    if deleted == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found.",
        )
    return {"document_id": document_id, "deleted_chunks": deleted}

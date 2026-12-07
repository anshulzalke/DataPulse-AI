-- =============================================================================
-- DataPulse AI - Operational Monitoring & RAG Knowledge Base (ops schema)
-- Tracks ETL pipeline runs, data quality audit logs, and pgvector embeddings.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Pipeline Execution Telemetry
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ops.pipeline_runs (
    run_id               BIGSERIAL PRIMARY KEY,
    pipeline_name        VARCHAR(150) NOT NULL,
    dag_id               VARCHAR(150),
    task_id              VARCHAR(150),
    execution_id         VARCHAR(128) UNIQUE,
    status               VARCHAR(32) NOT NULL
                         CHECK (status IN ('pending', 'running', 'success', 'failed', 'partial_success', 'cancelled')),
    trigger_type         VARCHAR(50) NOT NULL DEFAULT 'scheduled',
    started_at           TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    completed_at         TIMESTAMP WITH TIME ZONE,
    duration_seconds     NUMERIC(10, 3),
    records_extracted    INTEGER NOT NULL DEFAULT 0,
    records_transformed  INTEGER NOT NULL DEFAULT 0,
    records_loaded       INTEGER NOT NULL DEFAULT 0,
    records_rejected     INTEGER NOT NULL DEFAULT 0,
    error_message        TEXT,
    metadata             JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at           TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pipeline_runs_pipeline_name
    ON ops.pipeline_runs (pipeline_name);
CREATE INDEX IF NOT EXISTS idx_pipeline_runs_status
    ON ops.pipeline_runs (status);
CREATE INDEX IF NOT EXISTS idx_pipeline_runs_started_at
    ON ops.pipeline_runs (started_at DESC);


-- -----------------------------------------------------------------------------
-- Data Quality Audit Logs
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ops.data_quality_logs (
    log_id           BIGSERIAL PRIMARY KEY,
    run_id           BIGINT REFERENCES ops.pipeline_runs(run_id) ON DELETE SET NULL,
    schema_name      VARCHAR(64) NOT NULL DEFAULT 'staging',
    table_name       VARCHAR(150) NOT NULL,
    rule_name        VARCHAR(150) NOT NULL,
    rule_type        VARCHAR(64) NOT NULL,
    severity         VARCHAR(20) NOT NULL DEFAULT 'error'
                     CHECK (severity IN ('info', 'warning', 'error', 'critical')),
    status           VARCHAR(20) NOT NULL
                     CHECK (status IN ('passed', 'failed', 'warned')),
    records_checked  INTEGER NOT NULL DEFAULT 0,
    records_failed   INTEGER NOT NULL DEFAULT 0,
    failure_rate     NUMERIC(6, 4) NOT NULL DEFAULT 0,
    sample_failures  JSONB NOT NULL DEFAULT '[]'::jsonb,
    details          TEXT,
    checked_at       TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dq_logs_run_id
    ON ops.data_quality_logs (run_id);
CREATE INDEX IF NOT EXISTS idx_dq_logs_table_name
    ON ops.data_quality_logs (schema_name, table_name);
CREATE INDEX IF NOT EXISTS idx_dq_logs_status
    ON ops.data_quality_logs (status);
CREATE INDEX IF NOT EXISTS idx_dq_logs_checked_at
    ON ops.data_quality_logs (checked_at DESC);


-- -----------------------------------------------------------------------------
-- RAG Knowledge Base Document Chunks (pgvector 1536-dim + HNSW index)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ops.document_chunks (
    chunk_id         BIGSERIAL PRIMARY KEY,
    document_id      VARCHAR(128) NOT NULL,
    document_name    VARCHAR(255) NOT NULL,
    source_path      TEXT,
    document_type    VARCHAR(50) NOT NULL DEFAULT 'pdf',
    chunk_index      INTEGER NOT NULL CHECK (chunk_index >= 0),
    content          TEXT NOT NULL,
    token_count      INTEGER,
    embedding        vector(1536),
    metadata         JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at       TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_document_chunks_doc_idx UNIQUE (document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_document_chunks_document_id
    ON ops.document_chunks (document_id);
CREATE INDEX IF NOT EXISTS idx_document_chunks_document_name
    ON ops.document_chunks (document_name);
CREATE INDEX IF NOT EXISTS idx_document_chunks_metadata_gin
    ON ops.document_chunks USING GIN (metadata);

-- HNSW index for fast approximate nearest-neighbor cosine similarity search
CREATE INDEX IF NOT EXISTS idx_document_chunks_embedding_hnsw
    ON ops.document_chunks
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- =============================================================================
-- DataPulse AI - PostgreSQL Database Initialization
-- Executed automatically by PostgreSQL Docker entrypoint on first boot.
-- =============================================================================

-- Enable pgvector extension for RAG embeddings and HNSW similarity search
CREATE EXTENSION IF NOT EXISTS vector;

-- Create logical warehouse schemas
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS dw;
CREATE SCHEMA IF NOT EXISTS ops;

-- Create dedicated metadata database for Apache Airflow if it does not exist
SELECT 'CREATE DATABASE airflow'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'airflow')\gexec

-- Execute schema and analytical view scripts in dependency order
\i /docker-entrypoint-initdb.d/schemas/01_staging.sql
\i /docker-entrypoint-initdb.d/schemas/02_star_schema.sql
\i /docker-entrypoint-initdb.d/schemas/03_monitoring_and_rag.sql
\i /docker-entrypoint-initdb.d/queries/analytical_views.sql

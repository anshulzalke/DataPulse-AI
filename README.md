# DataPulse AI

**DataPulse AI** is an end-to-end **Data Engineering, Star-Schema Analytics, Data Quality Monitoring, and AI Copilot (NL2SQL + pgvector RAG)** platform built with **PostgreSQL 16 + pgvector**, **Apache Airflow**, **Python ETL**, **FastAPI**, and **React + TypeScript + Tailwind CSS**.

---

## Architecture

### System Architecture

```mermaid
flowchart LR
    subgraph Sources["Data Sources"]
        CSV["sample_sales.csv"]
        JSON["sample_customers.json"]
        API["Product Catalog API<br/>(tenacity + mock fallback)"]
        DOCS["PDF / TXT / MD Docs"]
    end

    subgraph Orchestration["Apache Airflow (LocalExecutor)"]
        DAG1["datapulse_daily_etl (@daily)"]
        DAG2["datapulse_quality_audit (@hourly)"]
    end

    subgraph ETL["Python ETL & Quality Engine"]
        EXT["Extractors (CSV / JSON / API)"]
        DQ["Data Quality Engine<br/>(Quarantine -> data/processed/)"]
        TRANS["Cleaner & Star Schema Transformer"]
    end

    subgraph PG["PostgreSQL 16 + pgvector"]
        STG["staging.*<br/>stg_sales, stg_customers, stg_products"]
        DW["dw.* Star Schema<br/>dim_customers, dim_products, dim_date, fact_sales<br/>+ Analytical Views"]
        OPS["ops.* Telemetry & RAG<br/>pipeline_runs, data_quality_logs, document_chunks (HNSW)"]
    end

    subgraph Backend["FastAPI Backend (:8000)"]
        NL2SQL["NL2SQL Service<br/>(Read-Only dw.* SQL Guard)"]
        RAG["RAG Service<br/>(pgvector 1536-dim + Citations)"]
        MON["Analytics & Monitoring APIs"]
    end

    subgraph Clients["Consumers"]
        UI["React + Vite + Recharts UI (:5173)"]
        PBI["Power BI Desktop / Service"]
    end

    CSV --> EXT
    JSON --> EXT
    API --> EXT
    DAG1 --> EXT --> DQ --> TRANS
    TRANS --> STG --> DW
    DQ --> OPS
    DAG2 --> DW
    DAG2 --> OPS
    DOCS --> RAG --> OPS
    DW --> NL2SQL
    DW --> MON
    OPS --> MON
    Backend --> UI
    DW --> PBI
```

### PostgreSQL Star Schema (`dw` schema)

```mermaid
erDiagram
    dw_dim_date ||--o{ dw_fact_sales : "date_key"
    dw_dim_customers ||--o{ dw_fact_sales : "customer_key"
    dw_dim_products ||--o{ dw_fact_sales : "product_key"

    dw_dim_date {
        int date_key PK
        date full_date
        smallint year
        smallint quarter
        smallint month
        varchar year_month
        boolean is_weekend
    }

    dw_dim_customers {
        bigint customer_key PK
        varchar customer_id UK
        varchar full_name
        varchar email
        varchar segment
        varchar region
        varchar country
    }

    dw_dim_products {
        bigint product_key PK
        varchar product_id UK
        varchar product_name
        varchar category
        varchar brand
        numeric unit_cost
        numeric unit_price
    }

    dw_fact_sales {
        bigint sales_key PK
        varchar order_id
        varchar order_line_id
        int date_key FK
        bigint customer_key FK
        bigint product_key FK
        int quantity
        numeric gross_amount
        numeric net_amount
        numeric cost_amount
        numeric profit_amount
    }
```

---

## Project Structure

```text
datapulse-ai/
├── airflow/dags/              # @daily ETL DAG & @hourly data quality audit DAG
├── backend/app/               # FastAPI app, SQL security guard, NL2SQL, RAG, monitoring APIs
├── data/
│   ├── raw/                   # sample_sales.csv (500 rows) & sample_customers.json (100 records)
│   ├── processed/             # Quarantined dirty records exported by DataQualityEngine
│   └── docs/                  # Uploaded PDF/TXT/MD files for RAG indexing
├── database/
│   ├── init.sql               # Enables pgvector, creates staging/dw/ops & airflow DB, loads schemas
│   ├── schemas/               # 01_staging.sql, 02_star_schema.sql, 03_monitoring_and_rag.sql
│   └── queries/               # analytical_views.sql (vw_monthly_sales, vw_category_performance, vw_regional_sales)
├── docker/                    # Dockerfile.backend, Dockerfile.frontend, Dockerfile.airflow
├── etl/                       # Extractors, DataQualityEngine, Cleaner, WarehouseTransformer, PostgresLoader
├── frontend/                  # React + TypeScript + Tailwind CSS + Recharts SPA
├── tests/                     # pytest suites for ETL quality engine, Airflow DAGs, and NL2SQL security
└── docker-compose.yml         # Multi-container orchestration
```

---

## Quick Start (Docker Compose)

1. **Create your `.env` file** (if not already present) and optionally set `OPENAI_API_KEY`:
   ```bash
   cp .env.example .env
   ```
   > **Note:** Both the NL2SQL service and RAG embeddings include deterministic local fallbacks when `OPENAI_API_KEY` is left as the placeholder, so all features work out of the box.

2. **Build and launch all services**:
   ```bash
   docker-compose up --build -d
   ```

3. **Check service health**:
   ```bash
   docker-compose ps
   curl http://localhost:8000/health
   ```

4. **Trigger the initial ETL load** (or trigger `datapulse_daily_etl` in the Airflow UI):
   ```bash
   docker-compose exec backend python -m etl.pipeline_runner
   ```
   This extracts `sample_sales.csv` (500 rows) and `sample_customers.json` (100 records), quarantines ~8% anomalous records into `data/processed/`, upserts the Star Schema in `dw.*`, and logs telemetry into `ops.pipeline_runs` and `ops.data_quality_logs`.

5. **Access the interfaces**:
   - **Frontend Dashboard & AI Copilot**: http://localhost:5173
   - **FastAPI Swagger Docs**: http://localhost:8000/docs
   - **Apache Airflow UI**: http://localhost:8080 (`admin` / `admin`)
   - **PostgreSQL + pgvector**: `localhost:5432` (`datapulse` / `datapulse_password`, DB: `datapulse`)

---

## Running Automated Tests (`pytest`)

Run the full test suite inside the backend container (or a Python environment with `requirements.txt` installed):

```bash
docker-compose exec backend pytest -v tests/
```

Or run targeted test modules:

```bash
pytest -v tests/etl/test_quality_engine.py
pytest -v tests/backend/test_nl2sql.py
```

Frontend typecheck & production build:

```bash
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

---

## Sample NL-to-SQL Queries

Ask these questions in the **AI Copilot -> Data Chat (NL2SQL)** drawer (`POST /api/v1/nl2sql/query`):

| Natural-Language Question | Generated PostgreSQL Query (`dw.*` Read-Only) | Chart Type |
| --- | --- | --- |
| *"Show monthly net revenue and MoM growth trend"* | `SELECT year_month, total_orders, unique_customers, net_revenue, total_profit, profit_margin_pct, mom_growth_pct FROM dw.vw_monthly_sales ORDER BY year, month LIMIT 500` | `line` |
| *"Which product categories have the highest profit margin?"* | `SELECT category, total_orders, total_quantity, net_revenue, total_profit, profit_margin_pct, revenue_share_pct, revenue_rank FROM dw.vw_category_performance ORDER BY net_revenue DESC LIMIT 500` | `bar` |
| *"Revenue share by category"* | `SELECT category, total_orders, total_quantity, net_revenue, total_profit, profit_margin_pct, revenue_share_pct, revenue_rank FROM dw.vw_category_performance ORDER BY net_revenue DESC LIMIT 500` | `pie` |
| *"Break down regional sales revenue and average order value"* | `SELECT region, unique_customers, total_orders, net_revenue, total_profit, profit_margin_pct, avg_order_value, revenue_share_pct FROM dw.vw_regional_sales ORDER BY net_revenue DESC LIMIT 500` | `bar` |
| *"What are the top 10 best selling products by net revenue?"* | `SELECT p.product_name, p.category, p.brand, SUM(f.quantity) AS total_quantity, ROUND(SUM(f.net_amount), 2) AS net_revenue, ROUND(SUM(f.profit_amount), 2) AS total_profit FROM dw.fact_sales f JOIN dw.dim_products p ON f.product_key = p.product_key GROUP BY p.product_name, p.category, p.brand ORDER BY net_revenue DESC LIMIT 10` | `bar` |

All queries pass through `backend/app/core/security.py` (`validate_readonly_sql`), blocking `DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `TRUNCATE`, `GRANT`, stacked queries, and non-`dw.*` schema access, and execute in a `SET TRANSACTION READ ONLY` PostgreSQL transaction.

---

## Connecting Power BI to PostgreSQL

You can connect **Power BI Desktop** directly to the DataPulse AI Star Schema for BI dashboards:

1. In Power BI Desktop, click **Get Data -> Database -> PostgreSQL database**.
2. Enter the connection parameters:
   - **Server**: `localhost:5432` (or your host/IP if remote)
   - **Database**: `datapulse`
   - **Data Connectivity mode**: `Import` or `DirectQuery`
3. Under **Database** credentials:
   - **Username**: `datapulse` (matching `POSTGRES_USER` in `.env`)
   - **Password**: `datapulse_password` (matching `POSTGRES_PASSWORD` in `.env`)
   - For local Docker connections without TLS, disable encrypted connection warning if prompted.
4. Select the **`dw`** schema objects in the Navigator:
   - **Star Schema Tables**: `dw.fact_sales`, `dw.dim_customers`, `dw.dim_products`, `dw.dim_date`
   - **Pre-Aggregated Views**: `dw.vw_monthly_sales`, `dw.vw_category_performance`, `dw.vw_regional_sales`
5. Verify Star Schema relationships in Power BI's **Model** view:
   - `dw.fact_sales[date_key]` -> `dw.dim_date[date_key]` (Many-to-One)
   - `dw.fact_sales[customer_key]` -> `dw.dim_customers[customer_key]` (Many-to-One)
   - `dw.fact_sales[product_key]` -> `dw.dim_products[product_key]` (Many-to-One)

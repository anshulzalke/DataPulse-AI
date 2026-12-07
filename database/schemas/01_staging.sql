-- =============================================================================
-- DataPulse AI - Staging Layer Tables (staging schema)
-- Landing tables for raw/extracted records prior to quality checks and DW load.
-- =============================================================================

CREATE TABLE IF NOT EXISTS staging.stg_sales (
    staging_id       BIGSERIAL PRIMARY KEY,
    order_id         VARCHAR(64) NOT NULL,
    order_line_id    VARCHAR(64),
    order_date       DATE,
    order_timestamp  TIMESTAMP WITH TIME ZONE,
    customer_id      VARCHAR(64),
    product_id       VARCHAR(64),
    store_id         VARCHAR(64),
    region           VARCHAR(100),
    country          VARCHAR(100),
    channel          VARCHAR(50),
    quantity         INTEGER,
    unit_price       NUMERIC(12, 2),
    discount_amount  NUMERIC(12, 2) DEFAULT 0,
    tax_amount       NUMERIC(12, 2) DEFAULT 0,
    total_amount     NUMERIC(14, 2),
    currency         VARCHAR(10) DEFAULT 'USD',
    payment_method   VARCHAR(50),
    order_status     VARCHAR(50),
    source_system    VARCHAR(100) DEFAULT 'csv',
    batch_id         VARCHAR(64),
    is_processed     BOOLEAN NOT NULL DEFAULT FALSE,
    ingested_at      TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_stg_sales_order_id
    ON staging.stg_sales (order_id);
CREATE INDEX IF NOT EXISTS idx_stg_sales_batch_id
    ON staging.stg_sales (batch_id);
CREATE INDEX IF NOT EXISTS idx_stg_sales_is_processed
    ON staging.stg_sales (is_processed);
CREATE INDEX IF NOT EXISTS idx_stg_sales_ingested_at
    ON staging.stg_sales (ingested_at DESC);


CREATE TABLE IF NOT EXISTS staging.stg_customers (
    staging_id       BIGSERIAL PRIMARY KEY,
    customer_id      VARCHAR(64) NOT NULL,
    first_name       VARCHAR(100),
    last_name        VARCHAR(100),
    full_name        VARCHAR(200),
    email            VARCHAR(255),
    phone            VARCHAR(50),
    segment          VARCHAR(50),
    city             VARCHAR(100),
    state            VARCHAR(100),
    country          VARCHAR(100),
    region           VARCHAR(100),
    postal_code      VARCHAR(30),
    signup_date      DATE,
    is_active        BOOLEAN DEFAULT TRUE,
    source_system    VARCHAR(100) DEFAULT 'json',
    batch_id         VARCHAR(64),
    is_processed     BOOLEAN NOT NULL DEFAULT FALSE,
    ingested_at      TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_stg_customers_customer_id
    ON staging.stg_customers (customer_id);
CREATE INDEX IF NOT EXISTS idx_stg_customers_batch_id
    ON staging.stg_customers (batch_id);
CREATE INDEX IF NOT EXISTS idx_stg_customers_is_processed
    ON staging.stg_customers (is_processed);


CREATE TABLE IF NOT EXISTS staging.stg_products (
    staging_id       BIGSERIAL PRIMARY KEY,
    product_id       VARCHAR(64) NOT NULL,
    sku              VARCHAR(64),
    product_name     VARCHAR(255),
    category         VARCHAR(100),
    sub_category     VARCHAR(100),
    brand            VARCHAR(100),
    unit_cost        NUMERIC(12, 2),
    unit_price       NUMERIC(12, 2),
    currency         VARCHAR(10) DEFAULT 'USD',
    is_active        BOOLEAN DEFAULT TRUE,
    source_system    VARCHAR(100) DEFAULT 'api',
    batch_id         VARCHAR(64),
    is_processed     BOOLEAN NOT NULL DEFAULT FALSE,
    ingested_at      TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_stg_products_product_id
    ON staging.stg_products (product_id);
CREATE INDEX IF NOT EXISTS idx_stg_products_category
    ON staging.stg_products (category);
CREATE INDEX IF NOT EXISTS idx_stg_products_batch_id
    ON staging.stg_products (batch_id);
CREATE INDEX IF NOT EXISTS idx_stg_products_is_processed
    ON staging.stg_products (is_processed);

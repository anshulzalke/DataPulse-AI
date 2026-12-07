-- =============================================================================
-- DataPulse AI - Data Warehouse Star Schema (dw schema)
-- Conformed dimensions and central fact table with surrogate keys & indexes.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Dimension: Customers
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dw.dim_customers (
    customer_key     BIGSERIAL PRIMARY KEY,
    customer_id      VARCHAR(64) NOT NULL UNIQUE,
    first_name       VARCHAR(100),
    last_name        VARCHAR(100),
    full_name        VARCHAR(200) NOT NULL,
    email            VARCHAR(255),
    phone            VARCHAR(50),
    segment          VARCHAR(50),
    city             VARCHAR(100),
    state            VARCHAR(100),
    country          VARCHAR(100),
    region           VARCHAR(100),
    postal_code      VARCHAR(30),
    signup_date      DATE,
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dim_customers_region
    ON dw.dim_customers (region);
CREATE INDEX IF NOT EXISTS idx_dim_customers_country
    ON dw.dim_customers (country);
CREATE INDEX IF NOT EXISTS idx_dim_customers_segment
    ON dw.dim_customers (segment);


-- -----------------------------------------------------------------------------
-- Dimension: Products
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dw.dim_products (
    product_key      BIGSERIAL PRIMARY KEY,
    product_id       VARCHAR(64) NOT NULL UNIQUE,
    sku              VARCHAR(64),
    product_name     VARCHAR(255) NOT NULL,
    category         VARCHAR(100) NOT NULL,
    sub_category     VARCHAR(100),
    brand            VARCHAR(100),
    unit_cost        NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (unit_cost >= 0),
    unit_price       NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (unit_price >= 0),
    profit_margin    NUMERIC(12, 2) GENERATED ALWAYS AS (unit_price - unit_cost) STORED,
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dim_products_category
    ON dw.dim_products (category);
CREATE INDEX IF NOT EXISTS idx_dim_products_sub_category
    ON dw.dim_products (sub_category);
CREATE INDEX IF NOT EXISTS idx_dim_products_brand
    ON dw.dim_products (brand);


-- -----------------------------------------------------------------------------
-- Dimension: Date (YYYYMMDD integer surrogate key)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dw.dim_date (
    date_key         INTEGER PRIMARY KEY,
    full_date        DATE NOT NULL UNIQUE,
    year             SMALLINT NOT NULL,
    quarter          SMALLINT NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month            SMALLINT NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name       VARCHAR(20) NOT NULL,
    month_short      VARCHAR(3) NOT NULL,
    year_month       VARCHAR(7) NOT NULL,
    week_of_year     SMALLINT NOT NULL CHECK (week_of_year BETWEEN 1 AND 53),
    day_of_month     SMALLINT NOT NULL CHECK (day_of_month BETWEEN 1 AND 31),
    day_of_week      SMALLINT NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    day_name         VARCHAR(20) NOT NULL,
    is_weekend       BOOLEAN NOT NULL DEFAULT FALSE,
    is_holiday       BOOLEAN NOT NULL DEFAULT FALSE,
    fiscal_year      SMALLINT NOT NULL,
    fiscal_quarter   SMALLINT NOT NULL CHECK (fiscal_quarter BETWEEN 1 AND 4)
);

CREATE INDEX IF NOT EXISTS idx_dim_date_year_month
    ON dw.dim_date (year, month);
CREATE INDEX IF NOT EXISTS idx_dim_date_year_quarter
    ON dw.dim_date (year, quarter);
CREATE INDEX IF NOT EXISTS idx_dim_date_year_month_str
    ON dw.dim_date (year_month);

-- Seed calendar dates from 2020-01-01 through 2030-12-31
INSERT INTO dw.dim_date (
    date_key,
    full_date,
    year,
    quarter,
    month,
    month_name,
    month_short,
    year_month,
    week_of_year,
    day_of_month,
    day_of_week,
    day_name,
    is_weekend,
    is_holiday,
    fiscal_year,
    fiscal_quarter
)
SELECT
    TO_CHAR(gs, 'YYYYMMDD')::INTEGER         AS date_key,
    gs::DATE                                 AS full_date,
    EXTRACT(YEAR FROM gs)::SMALLINT          AS year,
    EXTRACT(QUARTER FROM gs)::SMALLINT       AS quarter,
    EXTRACT(MONTH FROM gs)::SMALLINT         AS month,
    TRIM(TO_CHAR(gs, 'Month'))               AS month_name,
    TO_CHAR(gs, 'Mon')                       AS month_short,
    TO_CHAR(gs, 'YYYY-MM')                   AS year_month,
    EXTRACT(WEEK FROM gs)::SMALLINT          AS week_of_year,
    EXTRACT(DAY FROM gs)::SMALLINT           AS day_of_month,
    EXTRACT(DOW FROM gs)::SMALLINT           AS day_of_week,
    TRIM(TO_CHAR(gs, 'Day'))                 AS day_name,
    EXTRACT(DOW FROM gs) IN (0, 6)           AS is_weekend,
    FALSE                                    AS is_holiday,
    EXTRACT(YEAR FROM gs)::SMALLINT          AS fiscal_year,
    EXTRACT(QUARTER FROM gs)::SMALLINT       AS fiscal_quarter
FROM generate_series('2020-01-01'::DATE, '2030-12-31'::DATE, '1 day'::INTERVAL) AS gs
ON CONFLICT (date_key) DO NOTHING;


-- -----------------------------------------------------------------------------
-- Fact: Sales
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dw.fact_sales (
    sales_key        BIGSERIAL PRIMARY KEY,
    order_id         VARCHAR(64) NOT NULL,
    order_line_id    VARCHAR(64),
    date_key         INTEGER NOT NULL REFERENCES dw.dim_date(date_key),
    customer_key     BIGINT NOT NULL REFERENCES dw.dim_customers(customer_key),
    product_key      BIGINT NOT NULL REFERENCES dw.dim_products(product_key),
    region           VARCHAR(100),
    country          VARCHAR(100),
    channel          VARCHAR(50),
    payment_method   VARCHAR(50),
    order_status     VARCHAR(50) NOT NULL DEFAULT 'completed',
    currency         VARCHAR(10) NOT NULL DEFAULT 'USD',
    quantity         INTEGER NOT NULL CHECK (quantity > 0),
    unit_price       NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    unit_cost        NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (unit_cost >= 0),
    discount_amount  NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    tax_amount       NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    gross_amount     NUMERIC(14, 2) NOT NULL CHECK (gross_amount >= 0),
    net_amount       NUMERIC(14, 2) NOT NULL,
    cost_amount      NUMERIC(14, 2) NOT NULL DEFAULT 0,
    profit_amount    NUMERIC(14, 2) NOT NULL DEFAULT 0,
    batch_id         VARCHAR(64),
    created_at       TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_fact_sales_order_line UNIQUE NULLS NOT DISTINCT (order_id, order_line_id)
);

CREATE INDEX IF NOT EXISTS idx_fact_sales_date_key
    ON dw.fact_sales (date_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_customer_key
    ON dw.fact_sales (customer_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_product_key
    ON dw.fact_sales (product_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_region
    ON dw.fact_sales (region);
CREATE INDEX IF NOT EXISTS idx_fact_sales_order_id
    ON dw.fact_sales (order_id);
CREATE INDEX IF NOT EXISTS idx_fact_sales_date_product
    ON dw.fact_sales (date_key, product_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_date_region
    ON dw.fact_sales (date_key, region);

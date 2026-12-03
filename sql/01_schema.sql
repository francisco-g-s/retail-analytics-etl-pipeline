CREATE SCHEMA IF NOT EXISTS bi_sales;

-- 1. Auditoría y observabilidad de ejecuciones ETL
CREATE TABLE IF NOT EXISTS bi_sales.etl_runs (
    run_id SERIAL PRIMARY KEY,
    started_at TIMESTAMP NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMP,
    status VARCHAR(20) NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
    rows_processed INTEGER NOT NULL DEFAULT 0 CHECK (rows_processed >= 0),
    error_message TEXT
);

-- 2. Dimensión de productos
CREATE TABLE IF NOT EXISTS bi_sales.dim_productos (
    product_id VARCHAR(50) PRIMARY KEY,
    product_name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    unit_cost NUMERIC(12, 2) NOT NULL CHECK (unit_cost >= 0),
    stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- 3. Tabla de hechos de ventas
CREATE TABLE IF NOT EXISTS bi_sales.fact_ventas (
    order_id VARCHAR(50) PRIMARY KEY,
    order_date DATE NOT NULL,
    product_id VARCHAR(50) NOT NULL REFERENCES bi_sales.dim_productos(product_id),
    channel VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    discount_amount NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    net_revenue NUMERIC(12, 2) NOT NULL CHECK (net_revenue >= 0),
    gross_margin NUMERIC(12, 2) NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fact_ventas_order_date
    ON bi_sales.fact_ventas(order_date);

CREATE INDEX IF NOT EXISTS idx_fact_ventas_product_id
    ON bi_sales.fact_ventas(product_id);
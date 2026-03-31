USE roseamor_stage;

-- Tabla CUSTOMERS (Stage)
CREATE TABLE customers (
    customer_id VARCHAR(20) PRIMARY KEY, 
    name VARCHAR(100),
    country VARCHAR(50),
    segment VARCHAR(50),
    created_at DATE,
    stage_load_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla PRODUCTS (Stage)
CREATE TABLE products (
    sku VARCHAR(20) PRIMARY KEY,
    category VARCHAR(50),
    cost DECIMAL(10, 2),
    active BOOLEAN,
    stage_load_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla ORDERS (Stage)
CREATE TABLE orders (
    order_id VARCHAR(20) PRIMARY KEY,
    customer_id VARCHAR(20),
    sku VARCHAR(20),
    quantity INT,
    unit_price DECIMAL(10, 2),
    order_date DATETIME, -- Volvemos a exigir que sea fecha válida
    channel VARCHAR(50),
    stage_load_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);



-- ============================================================
-- TABLAS DE RECHAZADOS 
-- ============================================================

-- Tabla CUSTOMERS rechazados
CREATE TABLE customers_rejected (
    customer_id     VARCHAR(20),
    name            VARCHAR(100),
    country         VARCHAR(50),
    segment         VARCHAR(50),
    created_at      VARCHAR(50),         
    reject_reason   VARCHAR(255),
    rejected_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    stage_load_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla PRODUCTS rechazados
CREATE TABLE products_rejected (
    sku             VARCHAR(20),
    category        VARCHAR(50),
    cost            VARCHAR(50),         
    active          VARCHAR(10),         
    reject_reason   VARCHAR(255),
    rejected_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    stage_load_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla ORDERS rechazados
CREATE TABLE orders_rejected (
    order_id        VARCHAR(20),
    customer_id     VARCHAR(20),
    sku             VARCHAR(20),
    quantity        VARCHAR(20),         -- VARCHAR igual que en raw
    unit_price      VARCHAR(20),         -- VARCHAR igual que en raw
    order_date      VARCHAR(50),         -- VARCHAR igual que en raw
    channel         VARCHAR(50),
    reject_reason   VARCHAR(255),
    rejected_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    stage_load_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


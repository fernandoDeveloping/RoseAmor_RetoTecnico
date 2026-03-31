USE roseamor_dw;

-- 1. DIMENSIÓN CLIENTES (Dim_Customers)
CREATE TABLE dim_customers (
    customer_id VARCHAR(20) PRIMARY KEY,
    name VARCHAR(100),
    country VARCHAR(50),
    segment VARCHAR(50),
    created_at DATE,
    dw_last_update TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- 2. DIMENSIÓN PRODUCTOS (Dim_Products)
CREATE TABLE dim_products (
    sku VARCHAR(20) PRIMARY KEY,
    category VARCHAR(50),
    cost DECIMAL(10, 2),
    active BOOLEAN,
    dw_last_update TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- 3. TABLA DE HECHOS (Fact_Orders)
-- Esta es la tabla central de tu modelo estrella
CREATE TABLE fact_orders (
    order_id VARCHAR(20) PRIMARY KEY,
    customer_id VARCHAR(20),
    sku VARCHAR(20),
    order_date DATETIME,
    channel VARCHAR(50),
    quantity INT,
    unit_price DECIMAL(10, 2),
    
    -- Métricas pre-calculadas para Business Intelligence
    total_sales DECIMAL(12, 2), -- (quantity * unit_price)
    total_cost DECIMAL(12, 2),  -- (quantity * cost del producto)
    margin DECIMAL(12, 2),      -- (total_sales - total_cost)
    
    dw_last_update TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    -- Llaves foráneas que forman las "puntas" de la estrella
    FOREIGN KEY (customer_id) REFERENCES dim_customers(customer_id),
    FOREIGN KEY (sku) REFERENCES dim_products(sku)
);
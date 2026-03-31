# Se genera las bases de acuerdo a las fases necesarias
CREATE SCHEMA roseamor_raw;
CREATE SCHEMA roseamor_stage;
CREATE SCHEMA roseamor_dw;

-- 1. 
USE roseamor_raw;

-- 2. Creación de la tabla CUSTOMERS (Clientes)
CREATE TABLE customers (
    customer_id VARCHAR(20),
    name VARCHAR(100),
    country VARCHAR(50),
    segment VARCHAR(50),
    created_at VARCHAR(50),
    etl_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Creación de la tabla PRODUCTS (Productos)
CREATE TABLE products (
    sku VARCHAR(20),
    category VARCHAR(50),
    cost DECIMAL(10, 2),
    active BOOLEAN, -- En MySQL esto se traduce automáticamente a TINYINT(1)
    etl_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Creación de la tabla ORDERS (Órdenes/Pedidos)
CREATE TABLE orders (
    order_id VARCHAR(20),
    customer_id VARCHAR(20),
    sku VARCHAR(20),
    quantity INT,
    unit_price DECIMAL(10, 2),
    order_date VARCHAR(50),
    channel VARCHAR(50),
    etl_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


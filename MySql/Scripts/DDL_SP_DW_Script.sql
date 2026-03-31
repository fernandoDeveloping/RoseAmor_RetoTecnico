DELIMITER //

-- SP para Cargar Clientes
DROP PROCEDURE IF EXISTS roseamor_dw.sp_load_dim_customers//
CREATE PROCEDURE roseamor_dw.sp_load_dim_customers()
BEGIN
    INSERT INTO roseamor_dw.dim_customers (customer_id, name, country, segment, created_at)
    SELECT customer_id, name, country, segment, created_at
    FROM roseamor_stage.customers
    ON DUPLICATE KEY UPDATE 
        name = VALUES(name),
        country = VALUES(country),
        segment = VALUES(segment);
END //

-- SP para Cargar Productos
DROP PROCEDURE IF EXISTS roseamor_dw.sp_load_dim_products//
CREATE PROCEDURE roseamor_dw.sp_load_dim_products()
BEGIN
    INSERT INTO roseamor_dw.dim_products (sku, category, cost, active)
    SELECT sku, category, cost, active
    FROM roseamor_stage.products
    ON DUPLICATE KEY UPDATE 
        category = VALUES(category),
        cost = VALUES(cost),
        active = VALUES(active);
END //

-- SP para Cargar las Ventas (Tabla de Hechos)
DELIMITER //

DROP PROCEDURE IF EXISTS roseamor_dw.sp_load_fact_orders//
CREATE PROCEDURE roseamor_dw.sp_load_fact_orders()
BEGIN
    INSERT INTO roseamor_dw.fact_orders (
        order_id, customer_id, sku, order_date, channel, 
        quantity, unit_price, total_sales, total_cost, margin
    )
    SELECT 
        o.order_id,
        o.customer_id,
        o.sku,
        o.order_date,
        o.channel,
        o.quantity,
        o.unit_price,
        (o.quantity * o.unit_price) AS total_sales,
        (o.quantity * p.cost) AS total_cost,
        ((o.quantity * o.unit_price) - (o.quantity * p.cost)) AS margin
    FROM roseamor_stage.orders o
    -- El INNER JOIN actúa como un filtro natural: 
    -- Si el producto o el cliente no existen, el pedido no pasa al DW.
    INNER JOIN roseamor_dw.dim_products p ON o.sku = p.sku
    INNER JOIN roseamor_dw.dim_customers c ON o.customer_id = c.customer_id
    WHERE o.order_date IS NOT NULL
    ON DUPLICATE KEY UPDATE 
        customer_id = VALUES(customer_id),
        sku = VALUES(sku),
        order_date = VALUES(order_date),
        channel = VALUES(channel),
        quantity = VALUES(quantity),
        unit_price = VALUES(unit_price),
        total_sales = VALUES(total_sales),
        total_cost = VALUES(total_cost),
        margin = VALUES(margin);
END //

DELIMITER ;

-- SP Maestro para orquestar la carga
DROP PROCEDURE IF EXISTS roseamor_dw.sp_run_all_dw//
CREATE PROCEDURE roseamor_dw.sp_run_all_dw()
BEGIN
    -- El orden es VITAL: Primero las dimensiones, luego los hechos
    -- Si cargas las órdenes primero, fallará por las llaves foráneas.
    CALL roseamor_dw.sp_load_dim_customers();
    CALL roseamor_dw.sp_load_dim_products();
    CALL roseamor_dw.sp_load_fact_orders();
END //

DELIMITER ;



SELECT DISTINCT sku 
FROM roseamor_stage.orders 
WHERE sku NOT IN (SELECT sku FROM roseamor_stage.products);
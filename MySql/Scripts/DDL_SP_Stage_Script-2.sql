-- ============================================================
-- TABLA DE CONTROL INCREMENTAL (ejecutar solo una vez)
-- ============================================================
CREATE TABLE IF NOT EXISTS roseamor_stage.pipeline_control (
    tabla          VARCHAR(50) PRIMARY KEY,
    ultimo_proceso TIMESTAMP DEFAULT '2000-01-01 00:00:00'
);

INSERT IGNORE INTO roseamor_stage.pipeline_control (tabla) 
VALUES ('orders'), ('customers'), ('products');


-- ============================================================
-- SP CUSTOMERS INCREMENTAL
-- ============================================================
DROP PROCEDURE IF EXISTS roseamor_stage.sp_clean_customers;

DELIMITER //
CREATE PROCEDURE roseamor_stage.sp_clean_customers()
BEGIN
    DECLARE v_ultimo_proceso TIMESTAMP;
    DECLARE v_inicio_proceso TIMESTAMP;

    SET v_inicio_proceso = NOW();

    -- Leer marca de agua
    SELECT ultimo_proceso INTO v_ultimo_proceso
    FROM roseamor_stage.pipeline_control
    WHERE tabla = 'customers';

    -- 1. Rechazados nuevos
    INSERT INTO roseamor_stage.customers_rejected
        (customer_id, name, country, segment, created_at, reject_reason)
    SELECT
        customer_id, name, country, segment, created_at,
        CASE
            WHEN TRIM(customer_id) IS NULL OR TRIM(customer_id) = ''
                THEN 'customer_id nulo o vacío'
            WHEN created_at IS NOT NULL
                AND created_at != ''
                AND created_at NOT REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
                THEN CONCAT('Formato de fecha inválido: ', created_at)
            WHEN created_at IS NOT NULL
                AND created_at != ''
                AND created_at REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
                AND CAST(created_at AS DATE) IS NULL
                THEN CONCAT('Fecha no existe en el calendario: ', created_at)
        END AS reject_reason
    FROM roseamor_raw.customers
    WHERE etl_timestamp > v_ultimo_proceso        -- ← SOLO NUEVOS
      AND (
          TRIM(customer_id) IS NULL OR TRIM(customer_id) = ''
          OR (
              created_at IS NOT NULL AND created_at != ''
              AND (
                  created_at NOT REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
                  OR CAST(created_at AS DATE) IS NULL
              )
          )
      );

    -- 2. Válidos nuevos — INSERT o UPDATE si ya existe
    INSERT INTO roseamor_stage.customers
        (customer_id, name, country, segment, created_at)
    WITH RankedCustomers AS (
        SELECT
            TRIM(customer_id)                                               AS customer_id,
            COALESCE(NULLIF(TRIM(name),           ''), 'NO DISPONIBLE')     AS name,
            COALESCE(NULLIF(TRIM(UPPER(country)), ''), 'NO DISPONIBLE')     AS country,
            COALESCE(NULLIF(TRIM(UPPER(segment)), ''), 'NO DISPONIBLE')     AS segment,
            CASE
                WHEN created_at REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
                     AND CAST(created_at AS DATE) IS NOT NULL
                    THEN CAST(created_at AS DATE)
                ELSE NULL
            END                                                             AS clean_created_at,
            ROW_NUMBER() OVER(
                PARTITION BY TRIM(customer_id)
                ORDER BY etl_timestamp DESC
            )                                                               AS rn
        FROM roseamor_raw.customers
        WHERE etl_timestamp > v_ultimo_proceso    -- ← SOLO NUEVOS
          AND TRIM(customer_id) IS NOT NULL
          AND TRIM(customer_id) != ''
          AND (
              created_at IS NULL OR created_at = ''
              OR (
                  created_at REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
                  AND CAST(created_at AS DATE) IS NOT NULL
              )
          )
    )
    SELECT customer_id, name, country, segment, clean_created_at
    FROM RankedCustomers
    WHERE rn = 1
    -- Si el customer ya existe lo actualiza, no duplica
    ON DUPLICATE KEY UPDATE
        name       = VALUES(name),
        country    = VALUES(country),
        segment    = VALUES(segment),
        created_at = VALUES(created_at);

    -- 3. Actualizar marca de agua
    UPDATE roseamor_stage.pipeline_control
    SET ultimo_proceso = v_inicio_proceso
    WHERE tabla = 'customers';
END //
DELIMITER ;


-- ============================================================
-- SP PRODUCTS INCREMENTAL
-- ============================================================
DROP PROCEDURE IF EXISTS roseamor_stage.sp_clean_products;

DELIMITER //
CREATE PROCEDURE roseamor_stage.sp_clean_products()
BEGIN
    DECLARE v_ultimo_proceso TIMESTAMP;
    DECLARE v_inicio_proceso TIMESTAMP;

    SET v_inicio_proceso = NOW();

    -- Leer marca de agua
    SELECT ultimo_proceso INTO v_ultimo_proceso
    FROM roseamor_stage.pipeline_control
    WHERE tabla = 'products';

    -- 1. Rechazados nuevos
    INSERT INTO roseamor_stage.products_rejected
        (sku, category, cost, active, reject_reason)
    SELECT
        sku, category, cost, active,
        CASE
            WHEN TRIM(sku) IS NULL OR TRIM(sku) = ''
                THEN 'SKU nulo o vacío'
            WHEN cost IS NOT NULL
                AND TRIM(cost) != ''
                AND cost NOT REGEXP '^[0-9]+(\\.[0-9]+)?$'
                THEN CONCAT('Costo no es un número válido: ', cost)
            WHEN cost IS NOT NULL
                AND TRIM(cost) != ''
                AND cost REGEXP '^[0-9]+(\\.[0-9]+)?$'
                AND CAST(cost AS DECIMAL(10,2)) < 0
                THEN CONCAT('Costo negativo no permitido: ', cost)
            WHEN active IS NOT NULL
                AND TRIM(LOWER(active)) NOT IN ('1','0','true','false','yes','no')
                THEN CONCAT('Valor de active no reconocido: ', active)
        END AS reject_reason
    FROM roseamor_raw.products
    WHERE etl_timestamp > v_ultimo_proceso        -- ← SOLO NUEVOS
      AND (
          TRIM(sku) IS NULL OR TRIM(sku) = ''
          OR (cost IS NOT NULL AND TRIM(cost) != '' AND cost NOT REGEXP '^[0-9]+(\\.[0-9]+)?$')
          OR (
              cost IS NOT NULL AND TRIM(cost) != ''
              AND cost REGEXP '^[0-9]+(\\.[0-9]+)?$'
              AND CAST(cost AS DECIMAL(10,2)) < 0
          )
          OR (active IS NOT NULL AND TRIM(LOWER(active)) NOT IN ('1','0','true','false','yes','no'))
      );

    -- 2. Válidos nuevos — INSERT o UPDATE si ya existe
    INSERT INTO roseamor_stage.products
        (sku, category, cost, active)
    WITH RankedProducts AS (
        SELECT
            TRIM(sku)                                                       AS sku,
            COALESCE(NULLIF(TRIM(UPPER(category)), ''), 'NO DISPONIBLE')    AS category,
            CASE
                WHEN cost IS NULL OR TRIM(cost) = '' THEN NULL
                ELSE CAST(cost AS DECIMAL(10,2))
            END                                                             AS clean_cost,
            CASE
                WHEN TRIM(LOWER(active)) IN ('1','true','yes')  THEN TRUE
                WHEN TRIM(LOWER(active)) IN ('0','false','no')  THEN FALSE
                ELSE NULL
            END                                                             AS clean_active,
            ROW_NUMBER() OVER(
                PARTITION BY TRIM(sku)
                ORDER BY etl_timestamp DESC
            )                                                               AS rn
        FROM roseamor_raw.products
        WHERE etl_timestamp > v_ultimo_proceso    -- ← SOLO NUEVOS
          AND TRIM(sku) IS NOT NULL
          AND TRIM(sku) != ''
          AND (
              cost IS NULL OR TRIM(cost) = ''
              OR (cost REGEXP '^[0-9]+(\\.[0-9]+)?$' AND CAST(cost AS DECIMAL(10,2)) >= 0)
          )
          AND (
              active IS NULL
              OR TRIM(LOWER(active)) IN ('1','0','true','false','yes','no')
          )
    )
    SELECT sku, category, clean_cost, clean_active
    FROM RankedProducts
    WHERE rn = 1
    -- Si el SKU ya existe lo actualiza con los nuevos valores
    ON DUPLICATE KEY UPDATE
        category = VALUES(category),
        cost     = VALUES(cost),
        active   = VALUES(active);

    -- 3. Actualizar marca de agua
    UPDATE roseamor_stage.pipeline_control
    SET ultimo_proceso = v_inicio_proceso
    WHERE tabla = 'products';
END //
DELIMITER ;


-- ============================================================
-- SP ORDERS INCREMENTAL
-- ============================================================
DROP PROCEDURE IF EXISTS roseamor_stage.sp_clean_orders;

DELIMITER //
CREATE PROCEDURE roseamor_stage.sp_clean_orders()
BEGIN
    DECLARE v_ultimo_proceso TIMESTAMP;
    DECLARE v_inicio_proceso TIMESTAMP;

    SET v_inicio_proceso = NOW();

    -- Leer marca de agua
    SELECT ultimo_proceso INTO v_ultimo_proceso
    FROM roseamor_stage.pipeline_control
    WHERE tabla = 'orders';

    -- 1. Rechazados nuevos
    INSERT INTO roseamor_stage.orders_rejected
        (order_id, customer_id, sku, quantity, unit_price, order_date, channel, reject_reason)
    SELECT
        order_id, customer_id, sku, quantity, unit_price, order_date, channel,
        CASE
            WHEN TRIM(order_id) IS NULL OR TRIM(order_id) = ''
                THEN 'order_id nulo o vacío'
            WHEN order_date LIKE '%-13-%'
                THEN CONCAT('Mes inválido en fecha: ', order_date)
            WHEN order_date IS NOT NULL
                AND order_date != ''
                AND order_date NOT REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}( [0-9]{2}:[0-9]{2}:[0-9]{2})?$'
                THEN CONCAT('Formato de fecha inválido: ', order_date)
            WHEN quantity IS NOT NULL
                AND quantity NOT REGEXP '^[0-9]+$'
                THEN CONCAT('Quantity no es entero válido: ', quantity)
            WHEN unit_price IS NOT NULL
                AND TRIM(unit_price) != ''
                AND unit_price NOT REGEXP '^[0-9]+(\\.[0-9]+)?$'
                THEN CONCAT('unit_price no es número válido: ', unit_price)
        END AS reject_reason
    FROM roseamor_raw.orders
    WHERE etl_timestamp > v_ultimo_proceso        -- ← SOLO NUEVOS
      AND (
          TRIM(order_id) IS NULL OR TRIM(order_id) = ''
          OR order_date LIKE '%-13-%'
          OR (
              order_date IS NOT NULL AND order_date != ''
              AND order_date NOT REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}( [0-9]{2}:[0-9]{2}:[0-9]{2})?$'
          )
          OR (quantity IS NOT NULL AND quantity NOT REGEXP '^[0-9]+$')
          OR (
              unit_price IS NOT NULL AND TRIM(unit_price) != ''
              AND unit_price NOT REGEXP '^[0-9]+(\\.[0-9]+)?$'
          )
      );

    -- 2. Válidos nuevos — INSERT o UPDATE si ya existe
    INSERT INTO roseamor_stage.orders
        (order_id, customer_id, sku, quantity, unit_price, order_date, channel)
    WITH RankedOrders AS (
        SELECT
            order_id,
            COALESCE(NULLIF(TRIM(customer_id), ''), 'NO DISPONIBLE')        AS customer_id,
            COALESCE(NULLIF(TRIM(sku),         ''), 'NO DISPONIBLE')        AS sku,
            CAST(quantity AS SIGNED)                                        AS quantity,
            CASE
                WHEN unit_price IS NULL OR TRIM(unit_price) = '' THEN NULL
                ELSE CAST(unit_price AS DECIMAL(10,2))
            END                                                             AS unit_price,
            CASE
                WHEN order_date IS NULL OR TRIM(order_date) = '' THEN NULL
                ELSE CAST(order_date AS DATETIME)
            END                                                             AS clean_order_date,
            COALESCE(NULLIF(TRIM(channel), ''), 'NO DISPONIBLE')            AS channel,
            ROW_NUMBER() OVER(
                PARTITION BY order_id
                ORDER BY etl_timestamp DESC
            )                                                               AS rn
        FROM roseamor_raw.orders
        WHERE etl_timestamp > v_ultimo_proceso    -- ← SOLO NUEVOS
          AND TRIM(order_id) IS NOT NULL
          AND TRIM(order_id) != ''
          AND (order_date IS NULL OR order_date NOT LIKE '%-13-%')
          AND (
              order_date IS NULL OR TRIM(order_date) = ''
              OR order_date REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}( [0-9]{2}:[0-9]{2}:[0-9]{2})?$'
          )
          AND (quantity IS NULL OR quantity REGEXP '^[0-9]+$')
          AND (
              unit_price IS NULL OR TRIM(unit_price) = ''
              OR unit_price REGEXP '^[0-9]+(\\.[0-9]+)?$'
          )
    )
    SELECT order_id, customer_id, sku, quantity, unit_price, clean_order_date, channel
    FROM RankedOrders
    WHERE rn = 1
    -- Si el order_id ya existe lo actualiza con los nuevos valores
    ON DUPLICATE KEY UPDATE
        customer_id = VALUES(customer_id),
        sku         = VALUES(sku),
        quantity    = VALUES(quantity),
        unit_price  = VALUES(unit_price),
        order_date  = VALUES(order_date),
        channel     = VALUES(channel);

    -- 3. Actualizar marca de agua
    UPDATE roseamor_stage.pipeline_control
    SET ultimo_proceso = v_inicio_proceso
    WHERE tabla = 'orders';
END //
DELIMITER ;
select COUNT(*) from roseamor_raw.orders; 1515
select count(*) from roseamor_stage.orders; 1486
select count(*) from roseamor_stage.orders_rejected; 14

SELECT order_id, COUNT(*) AS total
FROM roseamor_raw.orders
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY total DESC;

-- 1.1 Ventas Totales (Ingresos)
SELECT 
    CONCAT('$', FORMAT(SUM(total_sales), 2)) AS Ventas_Totales
FROM fact_orders;

-- 1.2 Margen Total (Utilidad)
SELECT 
    CONCAT('$', FORMAT(SUM(margin), 2)) AS Margen_Total
FROM fact_orders;

-- 1.3 Número Total de Pedidos
SELECT 
    FORMAT(COUNT(DISTINCT order_id), 0) AS Numero_Pedidos
FROM fact_orders;

-- 1.4 Ticket Promedio (Ventas / Num. Pedidos)
SELECT 
    CONCAT('$', FORMAT(SUM(total_sales) / COUNT(DISTINCT order_id), 2)) AS Ticket_Promedio
FROM fact_orders;

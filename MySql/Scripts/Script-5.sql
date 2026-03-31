-- 1. Creamos el usuario 'analitica'. 
-- El símbolo '%' permite que se conecte desde cualquier red (ideal para Docker/Power BI local).
CREATE USER 'analitica'@'%' IDENTIFIED BY 'PowerBI_2026';

-- 2. Le damos permisos SOLO de lectura (SELECT) y SOLO para la base de datos DW.
GRANT SELECT ON roseamor_dw.* TO 'analitica'@'%';

-- 3. Refrescamos los privilegios para que MySQL aplique los cambios inmediatamente.
FLUSH PRIVILEGES;
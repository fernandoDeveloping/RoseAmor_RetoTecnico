# PROYECTO DE INTELIGENCIA COMERCIAL - ROSEAMOR

Este documento describe la arquitectura, el proceso de limpieza de datos
y el modelo analítico implementado para el sistema de reportes de RoseAmor.

---

1. LIMPIEZA DE DATOS Y JUSTIFICACIÓN (FASE STAGE)

---

Para asegurar la calidad e integridad de los datos antes de que lleguen a
los tomadores de decisiones, se implementó una fase de limpieza rigurosa
utilizando Procedimientos Almacenados.

Principales acciones de limpieza:

1. Manejo de valores nulos

   * Los valores nulos en columnas críticas fueron reemplazados.
   * Ejemplo: si un registro no tenía canal de venta, se asignó "NO DISPONIBLE".
   * Esto evita perder ventas en reportes mientras mantiene trazabilidad
     de datos faltantes.

2. Estandarización de textos

   * Se unificaron formatos de texto en categorías y países.
   * Ejemplo: "Ecuador" y "ecuador" ahora se contabilizan como un único valor.

3. Conversión y validación de tipos de datos

   * Validación del formato de fechas (order_date).
   * Verificación de que campos numéricos (quantity, unit_price)
     no tengan valores negativos o inconsistentes.

4. Cálculo de métricas base

   * Se calcularon métricas clave directamente en la base de datos:
     total_sales = quantity * unit_price
     margin      = total_sales - costs
   * Esto garantiza una única fuente de verdad y reduce la carga
     de procesamiento en la herramienta de visualización.

Motivo de esta fase:
Sin esta capa de limpieza, los KPIs (Ventas Totales, Margen,
Ticket Promedio) podrían presentar datos duplicados, valores
irreales o dimensiones fragmentadas.

---

2. MODELO DE DATOS PARA REPORTES

---

Para la capa analítica en Power BI se implementó un
Modelo Estrella.

Estructura del esquema: roseamor_dw

## TABLA DE HECHOS

fact_orders

Contiene las métricas transaccionales:

* quantity
* unit_price
* total_sales
* margin

Además incluye las llaves foráneas hacia las dimensiones.
Granularidad: nivel de ítem por orden.

## TABLAS DE DIMENSIÓN

dim_customers
dim_products

Contienen atributos descriptivos para análisis:

Ejemplos:

* País del cliente
* Categoría del producto
* Nombre del canal de venta

## DIMENSIÓN DE TIEMPO

Calendario generado directamente en Power BI usando DAX.

Permite análisis de inteligencia temporal:

* crecimiento mes a mes
* comparaciones año contra año (YoY)
* análisis por trimestre

## VENTAJAS DEL MODELO

* Optimizado para consultas analíticas.
* Permite filtrar millones de registros rápidamente.
* Hace que el uso en Power BI sea intuitivo para analistas
  y usuarios de negocio.


---

3. ADAPTABILIDAD DEL MODELO

---

Si un nuevo CSV incluye información adicional (por ejemplo:
"Método de Envío", "Campaña de Marketing" o "Descuentos"),
el modelo puede adaptarse mediante una actualización
estructural controlada.

Proceso de adaptación:

1. ACTUALIZACIÓN DEL ESQUEMA

   * Agregar nuevas columnas con ALTER TABLE en:
     roseamor_raw y roseamor_stage.
   * Si el dato es una nueva entidad, crear una
     nueva tabla de dimensión en roseamor_dw
     (ej. dim_shipping) y su llave en fact_orders.

2. ACTUALIZACIÓN DE STORED PROCEDURES

   * Modificar los procedimientos para capturar,
     limpiar y transformar el nuevo campo desde
     RAW → STAGE → DW.

3. ACTUALIZACIÓN EN POWER BI

   * Refrescar la fuente de datos.
   * Si existe una nueva dimensión, crear la
     relación 1:N con fact_orders.

Resultado:
La nueva dimensión queda disponible para filtros,
segmentadores y gráficos sin afectar la
arquitectura existente.


---

4. ARQUITECTURA IMPLEMENTADA (DATAOPS)

---

El sistema utiliza una arquitectura de datos por capas,
modular y escalable.

## CAPAS DE DATOS

1. FASE RAW
   Base: roseamor_raw

   * Zona de aterrizaje (Landing Zone).
   * Datos almacenados exactamente como llegan.
   * Funciona como respaldo histórico inmutable.

2. FASE STAGE
   Base: roseamor_stage

   * Zona de transformación.
   * Aplicación de reglas de limpieza.
   * Deduplicación y validaciones.

3. FASE DATA WAREHOUSE
   Base: roseamor_dw

   * Contiene el modelo estrella.
   * Datos listos para consumo por herramientas BI.

## MOTOR DE PROCESAMIENTO

Scripts de Python que actúan como ORQUESTADORES del flujo.

## PRIORIZACIÓN DE STORED PROCEDURES

Se utiliza el enfoque ELT (Extract, Load, Transform).

Proceso:

1. Python carga datos en la base
2. Python llama Stored Procedures
3. MySQL realiza las transformaciones

Ventajas:

* Mayor velocidad de procesamiento
* Menor tráfico de red
* Mayor seguridad
* Mejor escalabilidad

## CENTRO DE CONTROL

Aplicación web desarrollada con:

* Streamlit
* FastAPI

Funciones principales:

* Ingreso manual de datos vía API REST
* Ejecución del pipeline de datos
* Control de cada fase del proceso
* Visualización de logs de ejecución
* Monitoreo de errores o ejecuciones exitosas

---

## FIN DEL DOCUMENTO

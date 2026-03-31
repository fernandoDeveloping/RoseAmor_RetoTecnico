
---

# 🌹 Proyecto de Inteligencia Comercial - RoseAmor

Este documento detalla la arquitectura, el proceso de limpieza y el modelo de datos implementado para el sistema de reportes analíticos de RoseAmor.

---

## 📌 Descripción del Proyecto

Este proyecto es una solución integral **End-to-End de Ingeniería de Datos e Inteligencia de Negocios (BI)** desarrollada para RoseAmor.

Su objetivo principal es transformar datos transaccionales crudos en información estratégica y accionable. Para lograrlo:

* Se diseñó un pipeline automatizado (**enfoque ELT**)
* Se ingiere información operativa
* Se aplica limpieza rigurosa
* Se estructura en un **Data Warehouse en MySQL**

### 🔧 Componentes principales

* 🧠 Backend: FastAPI
* 🎛️ Centro de control: Streamlit
* 📊 Visualización: Power BI
* 🗄️ Base de datos: MySQL

El sistema culmina en un **dashboard corporativo de nivel ejecutivo**, enfocado en:

* Ventas
* Rentabilidad
* Comportamiento de clientes

---

## 🧹 1. Limpieza de Datos y Justificación (Fase Stage)

Para garantizar la calidad de los datos, se implementó una fase de limpieza usando **Stored Procedures**.

### 🔹 Principales acciones

#### ✅ Manejo de valores nulos

* Se reemplazan valores faltantes en columnas críticas
* Ejemplo: canal de venta → `"Unknown"`

#### ✅ Estandarización de textos

* Normalización de mayúsculas/minúsculas
* Evita duplicidades como:

  * `Ecuador` vs `ecuador`

#### ✅ Validación de tipos de datos

* Fechas (`order_date`)
* Campos numéricos (`quantity`, `unit_price`)
* Eliminación de valores negativos o inconsistentes

#### ✅ Cálculo de métricas base

* `total_sales = cantidad * precio`
* `margin = ventas - costos`

### 🎯 ¿Por qué es importante?

Garantiza que los KPIs sean **100% confiables**:

* Ventas Totales
* Margen
* Ticket Promedio

Sin esta capa:

* Datos duplicados
* Picos irreales
* Dimensiones fragmentadas

---

## 🧩 2. Modelo de Datos para Reportes

Se implementó un **Modelo Estrella (Star Schema)**, estándar en BI.

### 🗂️ Estructura (esquema `roseamor_dw`)

#### ⭐ Tabla de hechos

* `fact_orders`
* Contiene:

  * Cantidad
  * Precio
  * Ventas
  * Margen
* Granularidad: **ítem por orden**

#### 📊 Tablas de dimensiones

* `dim_customers`
* `dim_products`
* `dim_channels`

Incluyen atributos descriptivos:

* País
* Categoría
* Canal

#### 📅 Dimensión de tiempo

* Creada en Power BI con **DAX**
* Permite:

  * Análisis mensual
  * Crecimiento YoY

### 🚀 Ventajas

* Alto rendimiento en consultas
* Filtrado de millones de filas en milisegundos
* Interfaz intuitiva para negocio

---

## 🔄 3. Adaptabilidad del Modelo

Si llega nueva información (ej: CSV con nuevas dimensiones):

### 🧱 Paso 1: Actualizar esquema SQL

* `ALTER TABLE` en:

  * `roseamor_raw`
  * `roseamor_stage`
* Crear nuevas dimensiones si aplica:

  * Ej: `dim_shipping`

### ⚙️ Paso 2: Modificar Stored Procedures

* Ingesta del nuevo campo
* Limpieza
* Mapeo al Data Warehouse

### 📊 Paso 3: Actualizar Power BI

* Refrescar datos
* Crear relaciones:

  * `1:N` con `fact_orders`

### 🎨 Paso 4: Explotación visual

* Nuevos filtros
* Nuevos gráficos

👉 Todo sin romper la arquitectura existente.

---

## 🏗️ 4. Arquitectura (DataOps)

### 📦 Capas de datos

#### 🥇 RAW (`roseamor_raw`)

* Datos sin transformar
* Fuente original (CSV/API)
* Histórico inmutable

#### 🥈 STAGE (`roseamor_stage`)

* Limpieza y transformación
* Datos temporales

#### 🥉 DW (`roseamor_dw`)

* Data Warehouse final
* Modelo estrella listo para BI

---

### ⚙️ Procesamiento y Orquestación

#### 🐍 Scripts Python

* `raw.py`
* `stage.py`
* `dw.py`

#### 🔄 Enfoque ELT

* Transformaciones en **MySQL (Stored Procedures)**
* Ventajas:

  * Mayor velocidad
  * Menor tráfico de red
  * Más seguridad

---

### 🖥️ Centro de Control

* **Streamlit + FastAPI**
* Permite:

  * Ejecutar pipeline
  * Visualizar datos
  * Controlar procesos

---

## ⚡ 5. Guía de Instalación y Ejecución

### 📋 Requisitos

* Python **3.12+**
* MySQL Server
* Esquemas creados:

  * `roseamor_raw`
  * `roseamor_stage`
  * `roseamor_dw`

---

### 📦 Instalación

```bash
pip install -r requirements.txt
```

**Dependencias principales:**

* fastapi
* uvicorn
* streamlit
* pymysql
* pydantic
* requests

---

### 🚀 Backend (API REST)

```bash
python -m uvicorn api.main_api:app --reload --port 8000
```

* API: [http://localhost:8000](http://localhost:8000)
* Docs (Swagger): [http://localhost:8000/docs](http://localhost:8000/docs)

---

### 🎛️ Frontend (Streamlit)

```bash
streamlit run app/app.py
```

* Se abrirá en: [http://localhost:8501](http://localhost:8501)

---

## 🎯 Resultado Final

Un sistema completo de:

* 🔄 Pipeline de datos automatizado
* 🧠 Inteligencia de negocio
* 📊 Visualización ejecutiva

Que permite tomar decisiones basadas en datos confiables y actualizados.

---

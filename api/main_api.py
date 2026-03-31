from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import pymysql
from typing import List, Optional
import os
from datetime import date, datetime
from dotenv import load_dotenv
from ingesta_raw import cargar_archivos_raw
from stage import ejecutar_fase_stage
from roseamor_dw import ejecutar_fase_dw
import traceback

# ── Variables de entorno ──────────────────────────────────────────────────────
load_dotenv()

DB_USER     = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_HOST     = os.getenv('DB_HOST')
DB_PORT     = int(os.getenv('DB_PORT') or 3306)
DB_NAME     = os.getenv('DB_NAME')

app = FastAPI(title="RoseAmor Orders API")

DB_CONFIG = {
    'host':        DB_HOST,
    'user':        DB_USER,
    'password':    DB_PASSWORD,
    'database':    DB_NAME,
    'port':        DB_PORT,
    'cursorclass': pymysql.cursors.DictCursor
}

# ── Conexión ──────────────────────────────────────────────────────────────────
def get_db_connection():
    try:
        return pymysql.connect(**DB_CONFIG)
    except Exception as e:
        print(f"Error conectando a la BD: {e}")
        return None

# ── Modelos Pydantic ──────────────────────────────────────────────────────────
class OrderCreate(BaseModel):
    order_id:    str
    customer_id: str
    sku:         str
    quantity:    int
    unit_price:  Optional[float] = None
    order_date:  str
    channel:     str

class OrderResponse(BaseModel):
    order_id:    str
    customer_id: str
    order_date:  Optional[datetime] = None
    channel:     Optional[str] = None

    class Config:
        from_attributes = True

class CustomerCreate(BaseModel):
    customer_id: str
    name:        str
    country:     str
    segment:     str
    created_at:  Optional[str] = None

class ProductCreate(BaseModel):
    sku:      str
    category: str
    cost:     Optional[float] = None
    active:   Optional[bool]  = None

class PriceUpdate(BaseModel):
    cost: float
# ══════════════════════════════════════════════════════════════════════════════
# HEALTH CHECK
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/", tags=["Health Check"])
def read_root():
    return {"status": "API RoseAmor funcionando correctamente"}

# ══════════════════════════════════════════════════════════════════════════════
# ORDERS
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/orders/recent", response_model=List[OrderResponse], tags=["Orders"])
def get_recent_orders(limit: int = 5):
    """Obtiene las órdenes más recientes desde Stage."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión a la base de datos")
    try:
        with conn.cursor() as cursor:
            sql = """
                SELECT order_id, customer_id, order_date, channel
                FROM roseamor_stage.orders
                ORDER BY order_date DESC
                LIMIT %s
            """
            cursor.execute(sql, (limit,))
            return cursor.fetchall()
    except Exception as e:
        print(f"Error en query: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

@app.get("/orders/next-id", tags=["Orders"])
def get_next_order_id():
    """Genera el siguiente Order ID disponible consultando Stage."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión")
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT MAX(order_id) AS ultimo FROM roseamor_stage.orders"
            )
            result = cursor.fetchone()
            ultimo = result.get("ultimo") if result else None
            if not ultimo:
                return {"next_id": "O000001"}
            numero = int(ultimo[1:]) + 1
            return {"next_id": f"O{numero:06d}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

@app.get("/orders/{order_id}/exists", tags=["Orders"])
def order_exists(order_id: str):
    """Verifica si una orden ya existe en Stage."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión")
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT order_id FROM roseamor_stage.orders WHERE order_id = %s LIMIT 1",
                (order_id,)
            )
            result = cursor.fetchone()
            return {"exists": result is not None}
    finally:
        conn.close()

@app.post("/orders/", status_code=201, tags=["Orders"])
def create_order(order: OrderCreate):
    """Inserta una nueva orden en Raw."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión a la base de datos")
    try:
        with conn.cursor() as cursor:
            sql = """
                INSERT INTO roseamor_raw.orders
                    (order_id, customer_id, sku, quantity, unit_price, order_date, channel)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (
                order.order_id,
                order.customer_id,
                order.sku,
                order.quantity,
                order.unit_price,
                order.order_date,
                order.channel,
            ))
            conn.commit()
            return {"message": "Orden creada exitosamente", "order_id": order.order_id}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

# ══════════════════════════════════════════════════════════════════════════════
# CUSTOMERS
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/customers/all", tags=["Customers"])
def list_customers():
    """Lista todos los clientes desde Stage para el formulario de órdenes."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión")
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT customer_id, name FROM roseamor_stage.customers ORDER BY customer_id"
            )
            return cursor.fetchall()
    finally:
        conn.close()

@app.get("/customers/{customer_id}/exists", tags=["Customers"])
def customer_exists(customer_id: str):
    """Verifica si un cliente ya existe en Stage."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión")
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT customer_id, name, segment, country FROM roseamor_stage.customers WHERE customer_id = %s LIMIT 1",
                (customer_id,)
            )
            result = cursor.fetchone()
            return {"exists": result is not None, "data": result}
    finally:
        conn.close()

@app.post("/customers/", status_code=201, tags=["Customers"])
def create_customer(customer: CustomerCreate):
    """Inserta un nuevo cliente en Raw."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión")
    try:
        with conn.cursor() as cursor:
            sql = """
                INSERT INTO roseamor_raw.customers
                    (customer_id, name, country, segment, created_at)
                VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (
                customer.customer_id, customer.name,
                customer.country, customer.segment, customer.created_at
            ))
            conn.commit()
            return {"message": "Cliente creado", "customer_id": customer.customer_id}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

# ══════════════════════════════════════════════════════════════════════════════
# PRODUCTS
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/products/all", tags=["Products"])
def list_products():
    """Lista todos los productos activos desde Stage para el formulario de órdenes."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión")
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT sku, category, cost FROM roseamor_stage.products WHERE active = 1 ORDER BY sku"
            )
            return cursor.fetchall()
    finally:
        conn.close()

@app.get("/products/{sku}/exists", tags=["Products"])
def product_exists(sku: str):
    """Verifica si un SKU ya existe en Stage."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión")
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT sku, category, cost FROM roseamor_stage.products WHERE sku = %s LIMIT 1",
                (sku,)
            )
            result = cursor.fetchone()
            return {"exists": result is not None, "data": result}
    finally:
        conn.close()

@app.post("/products/", status_code=201, tags=["Products"])
def create_product(product: ProductCreate):
    """Inserta un nuevo producto en Raw."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión")
    try:
        with conn.cursor() as cursor:
            sql = """
                INSERT INTO roseamor_raw.products
                    (sku, category, cost, active)
                VALUES (%s, %s, %s, %s)
            """
            cursor.execute(sql, (
                product.sku, product.category,
                product.cost, product.active
            ))
            conn.commit()
            return {"message": "Producto creado", "sku": product.sku}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

# ══════════════════════════════════════════════════════════════════════════════
# PIPELINE
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/pipeline/raw", tags=["Pipeline"])
def pipeline_raw():
    """Ejecuta la ingesta de CSVs hacia la capa Raw."""
    try:
        cargar_archivos_raw()
        return {"status": "ok", "step": "raw", "message": "Ingesta Raw completada"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=traceback.format_exc())

@app.post("/pipeline/stage", tags=["Pipeline"])
def pipeline_stage():
    """Ejecuta la limpieza y carga hacia Stage."""
    try:
        ejecutar_fase_stage()
        return {"status": "ok", "step": "stage", "message": "Limpieza Stage completada"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=traceback.format_exc())

@app.post("/pipeline/dw", tags=["Pipeline"])
def pipeline_dw():
    """Ejecuta la carga al Data Warehouse."""
    try:
        ejecutar_fase_dw()
        return {"status": "ok", "step": "dw", "message": "Carga DW completada"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=traceback.format_exc())

@app.post("/pipeline/run", tags=["Pipeline"])
def pipeline_run_all():
    """Ejecuta el pipeline completo: Raw → Stage → DW."""
    results = {}
    try:
        cargar_archivos_raw()
        results["raw"] = "ok"
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Falló en Raw: {str(e)}")
    try:
        ejecutar_fase_stage()
        results["stage"] = "ok"
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Falló en Stage: {str(e)}")
    try:
        ejecutar_fase_dw()
        results["dw"] = "ok"
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Falló en DW: {str(e)}")

    return {"status": "ok", "steps": results, "message": "Pipeline completo ejecutado"}

@app.get("/products/{sku}/price", tags=["Products"])
def get_product_price(sku: str):
    """Obtiene el precio actual del producto desde Stage."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión")
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT sku, category, cost FROM roseamor_stage.products WHERE sku = %s LIMIT 1",
                (sku,)
            )
            result = cursor.fetchone()
            if not result:
                raise HTTPException(status_code=404, detail=f"Producto {sku} no encontrado")
            return result
    finally:
        conn.close()



@app.post("/products/{sku}/price", tags=["Products"])
def update_product_price(sku: str, payload: PriceUpdate):
    """Inserta nuevo registro en Raw con precio actualizado para el próximo pipeline."""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="Error de conexión")
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO roseamor_raw.products (sku, category, cost, active)
                SELECT sku, category, %s, active
                FROM roseamor_stage.products
                WHERE sku = %s
                LIMIT 1
                """,
                (payload.cost, sku)
            )
            conn.commit()
            return {
                "message": "Precio insertado en Raw. Se aplicará en el próximo pipeline.",
                "sku": sku,
                "new_cost": payload.cost
            }
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()
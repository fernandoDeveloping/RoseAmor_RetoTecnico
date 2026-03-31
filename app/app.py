import streamlit as st
import requests
import pandas as pd
from datetime import date
from pathlib import Path
import re
import time

# ── Configuración ─────────────────────────────────────────────────────────────
API_URL = "http://localhost:8000"

CHANNELS  = ["retail", "ecommerce", "export", "wholesale", "phone"]
SEGMENTS  = ["B2B", "B2C", "WHOLESALE", "RETAIL", "VIP"]
COUNTRIES = ["Ecuador", "Colombia", "Peru", "Chile", "Mexico", "USA", "Spain"]

PIPELINE_STEPS = [
    {"key": "raw",   "icon": "📥", "label": "1 · Ingesta Raw",    "desc": "Carga CSVs de /raw a la base de datos raw",  "color": "#2563eb"},
    {"key": "stage", "icon": "🧹", "label": "2 · Limpieza Stage", "desc": "Limpia, deduplica y valida hacia Stage",     "color": "#7c3aed"},
    {"key": "dw",    "icon": "🏛️", "label": "3 · Carga DW",       "desc": "Transforma y carga al Data Warehouse",      "color": "#059669"},
]

st.set_page_config(
    page_title="RoseAmor · Pipeline",
    page_icon="🌹",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Cargar CSS externo ────────────────────────────────────────────────────────
def load_css():
    css_path = Path(__file__).parent / "styles.css"
    if css_path.exists():
        with open(css_path) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
    else:
        st.warning("⚠️ No se encontró styles.css.")

load_css()

# ── Helpers API ───────────────────────────────────────────────────────────────
def api_get(path, params=None):
    try:
        r = requests.get(f"{API_URL}{path}", params=params, timeout=8)
        r.raise_for_status()
        return r.json(), None
    except requests.exceptions.ConnectionError:
        return None, "No se pudo conectar con la API."
    except requests.exceptions.Timeout:
        return None, "La API no respondió a tiempo (timeout 8s)."
    except requests.exceptions.HTTPError as e:
        try:    detail = e.response.json().get("detail", e.response.text)
        except: detail = e.response.text
        return None, f"Error HTTP {e.response.status_code}: {detail}"
    except Exception as e:
        return None, str(e)

def api_post(path, payload):
    try:
        r = requests.post(f"{API_URL}{path}", json=payload, timeout=15)
        r.raise_for_status()
        return r.json(), None
    except requests.exceptions.ConnectionError:
        return None, "No se pudo conectar con la API."
    except requests.exceptions.Timeout:
        return None, "La operación tardó demasiado (timeout 15s)."
    except requests.exceptions.HTTPError as e:
        try:    detail = e.response.json().get("detail", e.response.text)
        except: detail = e.response.text
        return None, f"Error {e.response.status_code}: {detail}"
    except Exception as e:
        return None, str(e)

def health_check():
    _, err = api_get("/")
    return err is None

def check_exists(endpoint):
    result, err = api_get(endpoint)
    if err:
        return None, None, err
    return result.get("exists", False), result.get("data"), None

@st.cache_data(ttl=60)
def load_products_list():
    data, err = api_get("/products/all")
    if err or not data:
        return [], {}
    opciones = [f"{p['sku']} — {p['category']}" for p in data]
    mapa     = {f"{p['sku']} — {p['category']}": p for p in data}
    return opciones, mapa

@st.cache_data(ttl=60)
def load_customers_list():
    data, err = api_get("/customers/all")
    if err or not data:
        return [], {}
    opciones = [f"{c['customer_id']} — {c['name']}" for c in data]
    mapa     = {f"{c['customer_id']} — {c['name']}": c for c in data}
    return opciones, mapa

@st.cache_data(ttl=10)
def get_next_order_id_sugerido():
    """Consulta el MAX desde Stage una sola vez. Sin bucles de verificación."""
    data, err = api_get("/orders/next-id")
    if not err and data and data.get("next_id"):
        return data["next_id"]
    data, err = api_get("/orders/recent", params={"limit": 1})
    if err or not data:
        return "O000001"
    try:
        numero = int(data[0]["order_id"][1:]) + 1
        return f"O{numero:06d}"
    except Exception:
        return "O000001"

# ── Validaciones ──────────────────────────────────────────────────────────────
def validar_orden(order_id, quantity, unit_price, order_date):
    errores = []
    if not order_id.strip():
        errores.append("Order ID es obligatorio")
    elif not re.match(r'^O\d+$', order_id.strip()):
        errores.append("Order ID debe tener formato O seguido de números (ej: O000127)")
    if quantity <= 0:
        errores.append("La cantidad debe ser mayor a 0")
    if unit_price < 0:
        errores.append("El precio unitario no puede ser negativo")
    if order_date > date.today():
        errores.append("La fecha de orden no puede ser futura")
    return errores

def validar_cliente(cust_id, cust_name):
    errores = []
    if not cust_id.strip():
        errores.append("Customer ID es obligatorio (ej: C0300)")
    elif not re.match(r'^C\d+$', cust_id.strip()):
        errores.append("Customer ID debe tener formato C seguido de números (ej: C0300)")
    if not cust_name.strip():
        errores.append("El nombre del cliente es obligatorio")
    elif len(cust_name.strip()) < 2:
        errores.append("El nombre debe tener al menos 2 caracteres")
    return errores

def validar_producto(sku, category, cost):
    errores = []
    if not sku.strip():
        errores.append("SKU es obligatorio")
    elif len(sku.strip()) < 3:
        errores.append("El SKU debe tener al menos 3 caracteres")
    if not category.strip():
        errores.append("La categoría es obligatoria")
    if cost < 0:
        errores.append("El costo no puede ser negativo")
    return errores

def mostrar_errores(errores):
    items = "".join(f"<li>{e}</li>" for e in errores)
    st.markdown(
        f"<div class='field-error'><strong>⚠️ Corrige los siguientes campos:</strong><ul>{items}</ul></div>",
        unsafe_allow_html=True
    )

# ── Session state defaults ────────────────────────────────────────────────────
for key in ["confirmar_precio", "ejecutar_orden", "orden_pendiente"]:
    if key not in st.session_state:
        st.session_state[key] = False if key != "orden_pendiente" else None

# ── Dialog modal de confirmación de precio ───────────────────────────────────
@st.dialog("⚠️ Confirmación de cambio de precio")
def dialog_confirmar_precio(op):
    st.markdown(f"""
    <div style='font-size:0.9rem;color:#78350f;line-height:1.6;margin-bottom:0.8rem'>
        Estás cambiando el precio del SKU <strong>{op["sku"]}</strong>.<br>
        Este cambio se registrará en Raw y el Warehouse se actualizará
        en la próxima ejecución del pipeline.
    </div>
    <div style='background:#fef3c7;border:1px solid #fcd34d;border-radius:8px;
                padding:0.5rem 1rem;font-size:1rem;font-weight:600;color:#92400e;
                display:inline-block;margin-bottom:1rem'>
        ${op["precio_viejo"]:.2f} &nbsp;→&nbsp; ${op["precio_nuevo"]:.2f}
    </div>
    """, unsafe_allow_html=True)

    col_si, col_no = st.columns(2)
    with col_si:
        if st.button("✅ Sí, confirmar", width="stretch"):
            st.session_state["confirmar_precio"] = False
            st.session_state["ejecutar_orden"]   = True
            st.rerun()
    with col_no:
        if st.button("❌ Cancelar", width="stretch"):
            st.session_state["confirmar_precio"] = False
            st.session_state["orden_pendiente"]  = None
            st.rerun()

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div class='sidebar-logo'>
        <div style='font-family:"Playfair Display",serif;font-size:1.7rem;color:#1a1a2e;line-height:1'>
            🌹 RoseAmor
        </div>
        <div style='font-size:0.7rem;color:#9ca3af;text-transform:uppercase;letter-spacing:.12em;margin-top:4px'>
            Pipeline Manager
        </div>
    </div>""", unsafe_allow_html=True)

    api_ok = health_check()
    st.markdown(
        f"<span class=\"{'badge-ok' if api_ok else 'badge-err'}\">{'● API activa' if api_ok else '● API inactiva'}</span>",
        unsafe_allow_html=True
    )
    if not api_ok:
        st.caption("Ejecuta: `uvicorn api.main_api:app --reload`")

    st.markdown("<br>", unsafe_allow_html=True)
    page = st.radio("Nav", [
        "📋 Órdenes recientes",
        "➕ Registrar datos",
        "⚙️ Ejecutar pipeline",
    ], label_visibility="collapsed")

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)
    st.markdown("<span style='font-size:0.7rem;color:#9ca3af'>v1.5 · ETL Dashboard</span>", unsafe_allow_html=True)

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class='hero-title'>Pipeline <span class='hero-accent'>Dashboard</span></div>
<div class='hero-sub'>RoseAmor · Data Engineering</div>
""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════════════
# PÁGINA 1 — Órdenes recientes
# ═══════════════════════════════════════════════════════════════════════════════
if page == "📋 Órdenes recientes":
    st.markdown("<div class='section-title'>Órdenes recientes</div>", unsafe_allow_html=True)
    st.markdown("<div class='section-sub'>Datos desde Stage</div>", unsafe_allow_html=True)

    col1, col2, _ = st.columns([1, 1, 4])
    with col1:
        limit = st.selectbox("Mostrar", [5, 10, 20, 50], index=1, label_visibility="collapsed")
    with col2:
        if st.button("🔄 Actualizar"):
            st.rerun()

    data, err = api_get("/orders/recent", params={"limit": limit})

    if err:
        st.error(f"❌ {err}")
    elif not data:
        st.info("No hay órdenes aún. Ve a **Registrar datos** para agregar la primera.")
    else:
        df = pd.DataFrame(data)
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            st.markdown(f"<div class='metric-card'><div class='label'>Total mostradas</div><div class='value'>{len(df)}</div></div>", unsafe_allow_html=True)
        with m2:
            ch = df["channel"].mode()[0] if "channel" in df.columns and not df.empty else "—"
            st.markdown(f"<div class='metric-card'><div class='label'>Canal principal</div><div class='value' style='font-size:1.3rem'>{ch}</div></div>", unsafe_allow_html=True)
        with m3:
            uc = df["customer_id"].nunique() if "customer_id" in df.columns else "—"
            st.markdown(f"<div class='metric-card'><div class='label'>Clientes únicos</div><div class='value'>{uc}</div></div>", unsafe_allow_html=True)
        with m4:
            try:
                last = pd.to_datetime(df["order_date"]).max().strftime("%Y-%m-%d") if "order_date" in df.columns else "—"
            except Exception:
                last = "—"
            st.markdown(f"<div class='metric-card'><div class='label'>Última orden</div><div class='value' style='font-size:1.1rem'>{last}</div></div>", unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.dataframe(df, width='stretch', hide_index=True)

# ═══════════════════════════════════════════════════════════════════════════════
# PÁGINA 2 — Registrar datos
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "➕ Registrar datos":
    st.markdown("<div class='section-title'>Registrar nuevos datos</div>", unsafe_allow_html=True)
    st.markdown("""
    <div class='tab-hint'>
        💡 Los datos se insertan en la capa <strong>Raw</strong>. Los campos con <strong>*</strong> son obligatorios.
        Luego ejecuta el pipeline para procesarlos hasta el Warehouse.
    </div>""", unsafe_allow_html=True)

    tab_order, tab_customer, tab_product = st.tabs(["🛒 Nueva Orden", "👤 Nuevo Cliente", "📦 Nuevo Producto"])

    # ══════════════════════════════════════════════════════════════════════════
    # TAB ORDEN
    # ══════════════════════════════════════════════════════════════════════════
    with tab_order:
        st.markdown("#### Orden de compra")

        prod_opciones, prod_mapa = load_products_list()
        cust_opciones, cust_mapa = load_customers_list()

        col_ref, _ = st.columns([1, 5])
        with col_ref:
            if st.button("🔄 Refrescar listas", key="refresh_listas",
                         help="Actualiza clientes y productos desde Stage"):
                st.cache_data.clear()
                st.rerun()

        if not cust_opciones:
            st.markdown("<div class='warn-box'>⚠️ No hay clientes en Stage. Registra un cliente y ejecuta el pipeline primero.</div>", unsafe_allow_html=True)
        if not prod_opciones:
            st.markdown("<div class='warn-box'>⚠️ No hay productos en Stage. Registra un producto y ejecuta el pipeline primero.</div>", unsafe_allow_html=True)

        precio_stage = float(prod_mapa[prod_opciones[0]].get("cost") or 0.0) if prod_opciones else 0.0

        # Order ID sugerido — editable por el usuario
        sugerido = get_next_order_id_sugerido()
        if "order_id_input" not in st.session_state:
            st.session_state["order_id_input"] = sugerido

        with st.form("form_order", clear_on_submit=True):
            # Order ID editable en la parte superior
            order_id_field = st.text_input(
                "🔖 Order ID *",
                value=st.session_state["order_id_input"],
                help="Generado automáticamente desde Stage. Puedes editarlo si es necesario."
            )

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Cliente**")
                if cust_opciones:
                    cust_sel = st.selectbox("Cliente *", cust_opciones,
                                            help="Clientes registrados en Stage")
                else:
                    cust_sel = None
                    st.text_input("Cliente *", value="Sin clientes disponibles", disabled=True)

                st.markdown("**Producto**")
                if prod_opciones:
                    prod_sel = st.selectbox("Producto (SKU) *", prod_opciones,
                                            help="Productos activos en Stage")
                else:
                    prod_sel = None
                    st.text_input("Producto *", value="Sin productos disponibles", disabled=True)

            with c2:
                st.markdown("**Detalles**")
                quantity     = st.number_input("Cantidad *", min_value=1, step=1, value=1)
                nuevo_precio = st.number_input(
                    "Precio unitario *",
                    min_value=0.0, value=precio_stage, step=0.01, format="%.2f",
                    help="Precio cargado desde Stage. Modifícalo si cambió."
                )
                order_date = st.date_input("Fecha de orden *", value=date.today())
                channel    = st.selectbox("Canal *", CHANNELS)

            submitted_o = st.form_submit_button(
                "➕ Registrar orden", width='stretch',
                disabled=(not cust_opciones or not prod_opciones)
            )

        # ── Post submit ───────────────────────────────────────────────────────
        if submitted_o:
            customer_id_val  = cust_mapa[cust_sel]["customer_id"] if cust_sel else ""
            sku_val          = prod_mapa[prod_sel]["sku"]          if prod_sel else ""
            precio_stage_val = float(prod_mapa[prod_sel].get("cost") or 0.0) if prod_sel else 0.0
            precio_cambio    = abs(nuevo_precio - precio_stage_val) > 0.001
            order_id_usado   = order_id_field.strip()

            errores = validar_orden(order_id_usado, quantity, nuevo_precio, order_date)

            # Verificar duplicado solo al guardar (una sola llamada)
            if not errores:
                exists, _, err_chk = check_exists(f"/orders/{order_id_usado}/exists")
                if err_chk:
                    st.warning(f"⚠️ No se pudo verificar duplicado: {err_chk}")
                elif exists:
                    # Sugerir el siguiente automáticamente
                    try:
                        siguiente = f"O{int(order_id_usado[1:]) + 1:06d}"
                    except Exception:
                        siguiente = sugerido
                    st.session_state["order_id_input"] = siguiente
                    errores.append(
                        f"La orden **{order_id_usado}** ya existe. "
                        f"El ID se actualizó a **{siguiente}** — presiona Registrar orden de nuevo."
                    )

            if errores:
                mostrar_errores(errores)
            else:
                # Limpiar el input para la próxima orden
                try:
                    st.session_state["order_id_input"] = f"O{int(order_id_usado[1:]) + 1:06d}"
                except Exception:
                    st.session_state["order_id_input"] = sugerido

                orden_datos = {
                    "order_id":     order_id_usado,
                    "customer_id":  customer_id_val,
                    "sku":          sku_val,
                    "quantity":     int(quantity),
                    "unit_price":   nuevo_precio,
                    "order_date":   str(order_date),
                    "channel":      channel,
                    "precio_viejo": precio_stage_val,
                    "precio_nuevo": nuevo_precio,
                }
                st.session_state["orden_pendiente"] = orden_datos

                if precio_cambio:
                    st.session_state["confirmar_precio"] = True
                    st.session_state["ejecutar_orden"]   = False
                else:
                    st.session_state["confirmar_precio"] = False
                    st.session_state["ejecutar_orden"]   = True

        # ── Modal de confirmación de precio ──────────────────────────────────────
        if st.session_state.get("confirmar_precio") and st.session_state.get("orden_pendiente"):
            dialog_confirmar_precio(st.session_state["orden_pendiente"])

                # ── Ejecutar orden ────────────────────────────────────────────────────
        if st.session_state.get("ejecutar_orden") and st.session_state.get("orden_pendiente"):
            st.session_state["ejecutar_orden"] = False
            op = st.session_state.pop("orden_pendiente")

            if abs(op.get("precio_nuevo", 0) - op.get("precio_viejo", 0)) > 0.001:
                with st.spinner(f"Actualizando precio de {op['sku']} en Raw..."):
                    _, upd_err = api_post(f"/products/{op['sku']}/price", {"cost": op["precio_nuevo"]})
                if upd_err:
                    st.warning(f"⚠️ No se pudo actualizar el precio: {upd_err}")
                else:
                    st.info(f"💰 Precio de **{op['sku']}** actualizado en Raw (${op['precio_nuevo']:.2f}).")

            payload = {k: v for k, v in op.items() if k not in ("precio_viejo", "precio_nuevo")}
            with st.spinner("Registrando orden..."):
                result, err = api_post("/orders/", payload)

            if err:
                st.error(f"❌ Error al registrar la orden: {err}")
            else:
                get_next_order_id_sugerido.clear()
                st.success(f"✅ Orden **{op['order_id']}** registrada exitosamente en Raw.")
                st.markdown(
                    f"<div class='info-box'>"
                    f"🔖 ID: <strong>{op['order_id']}</strong> · "
                    f"👤 Cliente: <strong>{op['customer_id']}</strong> · "
                    f"📦 SKU: <strong>{op['sku']}</strong> · "
                    f"💰 Precio: <strong>${op['unit_price']:.2f}</strong> · "
                    f"🗓️ Fecha: <strong>{op['order_date']}</strong>"
                    f"</div>",
                    unsafe_allow_html=True
                )
                st.caption("Ejecuta el pipeline para verla en el Warehouse.")

    # ══════════════════════════════════════════════════════════════════════════
    # TAB CLIENTE
    # ══════════════════════════════════════════════════════════════════════════
    with tab_customer:
        st.markdown("#### Nuevo cliente")

        with st.form("form_customer", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Identificación**")
                cust_id   = st.text_input("Customer ID *", placeholder="C0300",
                                          help="Formato: C seguido de números. Ej: C0300")
                cust_name = st.text_input("Nombre *", placeholder="Florería Bella")
            with c2:
                st.markdown("**Clasificación**")
                country    = st.selectbox("País *", COUNTRIES)
                segment    = st.selectbox("Segmento *", SEGMENTS,
                                          help="B2B: empresas · B2C: consumidores finales")
                created_at = st.date_input("Fecha de registro", value=date.today())
            submitted_c = st.form_submit_button("➕ Registrar cliente", width='stretch')

        if submitted_c:
            errores = validar_cliente(cust_id, cust_name)
            if created_at > date.today():
                errores.append("La fecha de registro no puede ser futura")
            if not errores and cust_id.strip():
                exists, data_found, err_chk = check_exists(f"/customers/{cust_id.strip()}/exists")
                if err_chk:
                    st.warning(f"⚠️ No se pudo verificar duplicado: {err_chk}")
                elif exists:
                    errores.append(
                        f"El cliente {cust_id.strip()} ya existe ({data_found.get('name','')})."
                    )
            if errores:
                mostrar_errores(errores)
            else:
                with st.spinner("Registrando cliente..."):
                    result, err = api_post("/customers/", {
                        "customer_id": cust_id.strip(),
                        "name":        cust_name.strip(),
                        "country":     country,
                        "segment":     segment,
                        "created_at":  str(created_at),
                    })
                if err:
                    st.error(f"❌ Error al registrar: {err}")
                else:
                    load_customers_list.clear()
                    st.success(f"✅ Cliente **{cust_id} — {cust_name}** registrado en Raw.")
                    st.caption("Ejecuta el pipeline para verlo en el Warehouse.")

    # ══════════════════════════════════════════════════════════════════════════
    # TAB PRODUCTO
    # ══════════════════════════════════════════════════════════════════════════
    with tab_product:
        st.markdown("#### Nuevo producto")

        with st.form("form_product", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Identificación**")
                prod_sku      = st.text_input("SKU *", placeholder="SKU-ROSAS-099",
                                              help="Código único, mínimo 3 caracteres")
                prod_category = st.text_input("Categoría *", placeholder="Rosas")
            with c2:
                st.markdown("**Precio y estado**")
                prod_cost   = st.number_input("Costo (USD)", min_value=0.0, step=0.01, format="%.2f")
                prod_active = st.selectbox("¿Producto activo?", ["Sí", "No"])
            submitted_p = st.form_submit_button("➕ Registrar producto", width='stretch')

        if submitted_p:
            errores = validar_producto(prod_sku, prod_category, prod_cost)
            if not errores and prod_sku.strip():
                exists, data_found, err_chk = check_exists(f"/products/{prod_sku.strip()}/exists")
                if err_chk:
                    st.warning(f"⚠️ No se pudo verificar duplicado: {err_chk}")
                elif exists:
                    errores.append(
                        f"El SKU {prod_sku.strip()} ya existe "
                        f"(categoría: {data_found.get('category','')}, costo: ${data_found.get('cost','')}). "
                        f"Usa un SKU diferente."
                    )
            if errores:
                mostrar_errores(errores)
            else:
                with st.spinner("Registrando producto..."):
                    result, err = api_post("/products/", {
                        "sku":      prod_sku.strip(),
                        "category": prod_category.strip(),
                        "cost":     float(prod_cost),
                        "active":   prod_active == "Sí",
                    })
                if err:
                    st.error(f"❌ Error al registrar: {err}")
                else:
                    load_products_list.clear()
                    st.success(f"✅ Producto **{prod_sku}** registrado en Raw.")
                    st.caption("Ejecuta el pipeline para verlo en el Warehouse.")

# ═══════════════════════════════════════════════════════════════════════════════
# PÁGINA 3 — Pipeline
# ═══════════════════════════════════════════════════════════════════════════════
elif page == "⚙️ Ejecutar pipeline":
    st.markdown("<div class='section-title'>Control del Pipeline ETL</div>", unsafe_allow_html=True)
    st.markdown("<div class='section-sub'>Ejecuta cada fase o el pipeline completo</div>", unsafe_allow_html=True)

    colors = ["#2563eb", "#7c3aed", "#059669"]
    for i, step in enumerate(PIPELINE_STEPS):
        st.markdown(f"""
        <div class='step-card' style='--accent:{colors[i]}'>
            <div style='font-size:1.6rem'>{step['icon']}</div>
            <div>
                <div class='step-label'>{step['label']}</div>
                <div class='step-desc'>{step['desc']}</div>
            </div>
        </div>""", unsafe_allow_html=True)

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)
    st.markdown("#### Ejecutar")

    if not health_check():
        st.warning("⚠️ La API no está disponible. No se puede ejecutar el pipeline.")
    else:
        col_all, col_r, col_s, col_d = st.columns(4)

        def run_step(key, label):
            with st.spinner(f"Ejecutando {label}..."):
                result, err = api_post(f"/pipeline/{key}", {})
                time.sleep(0.3)
            if err:
                st.error(f"❌ **{label}** falló:\n\n{err}")
            else:
                st.success(f"✅ **{label}** completado.")

        with col_all:
            if st.button("🚀 Pipeline completo", width='stretch'):
                run_step("run", "Pipeline completo")
        with col_r:
            if st.button("📥 Solo Raw",   width='stretch'):
                run_step("raw", "Ingesta Raw")
        with col_s:
            if st.button("🧹 Solo Stage", width='stretch'):
                run_step("stage", "Limpieza Stage")
        with col_d:
            if st.button("🏛️ Solo DW",    width='stretch'):
                run_step("dw", "Carga DW")

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)
    st.markdown("#### Vista del Warehouse")

    col_v1, col_v2, _ = st.columns([1, 1, 4])
    with col_v1:
        limit_dw = st.selectbox("Registros", [5, 10, 25], key="dw_limit")
    with col_v2:
        if st.button("🔄 Refrescar", key="refresh_dw"):
            st.rerun()

    data, err = api_get("/orders/recent", params={"limit": limit_dw})
    if err:
        st.warning(f"⚠️ No se pudo cargar la vista: {err}")
    elif data:
        st.dataframe(pd.DataFrame(data), width='stretch', hide_index=True)
        st.caption(f"Mostrando {len(data)} registros más recientes.")
    else:
        st.info("El Warehouse está vacío. Ejecuta el pipeline para cargarlo.")
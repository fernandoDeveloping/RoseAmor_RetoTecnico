from database import obtener_conexion
from sqlalchemy import text

def ejecutar_fase_dw():
    try:
        with obtener_conexion() as conexion:
            conexion.execute(text("CALL roseamor_dw.sp_run_all_dw();"))
        print("✅ ¡Éxito! El Data Warehouse ha sido actualizado con los últimos datos.")
    except Exception as e:
        print(f"❌ Error al cargar el DW:\n{e}")

if __name__ == "__main__":
    ejecutar_fase_dw()
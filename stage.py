from database import obtener_conexion
from sqlalchemy import text

def ejecutar_fase_stage():
    """
    Ejecuta el Stored Procedure maestro en la base de datos
    para limpiar, deduplicar y transformar los datos de Raw a Stage.
    """
    try:
        with obtener_conexion() as conexion:
            # Ejecutamos el Stored Procedure
            # La función text() le dice a SQLAlchemy que es un comando SQL crudo
            conexion.execute(text("CALL roseamor_stage.sp_run_all_stage();"))
            
        print("✅ ¡Éxito! Los datos han sido limpiados y cargados en la capa Stage.")
        
    except Exception as e:
        print(f"❌ Ocurrió un error al ejecutar la limpieza en Stage:\n{e}\n")

if __name__ == "__main__":
    print("🚀 Iniciando paso del pipeline: Fase Stage...\n")
    print("⏳ Llamando a los Stored Procedures de limpieza...")
    ejecutar_fase_stage()
    print("\n🏁 Paso Stage finalizado.")
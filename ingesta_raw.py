import os
import shutil 
import pandas as pd
from database import obtener_conexion

# Rutas de las carpetas
CARPETA_RAW = 'raw'
CARPETA_PROCESADOS = 'raw_processed'

def cargar_archivos_raw():
    # 1. Crear carpeta de procesados si no existe
    if not os.path.exists(CARPETA_PROCESADOS):
        os.makedirs(CARPETA_PROCESADOS)
        print(f"📁 Se creó la carpeta '{CARPETA_PROCESADOS}'.")

    # 2. Verificar que la carpeta raw exista
    if not os.path.exists(CARPETA_RAW):
        print(f"❌ No se encontró la carpeta '{CARPETA_RAW}'.")
        return

    # 3. Leer los archivos CSV
    archivos_csv = [f for f in os.listdir(CARPETA_RAW) if f.endswith('.csv')]
    
    if not archivos_csv:
        print(f"⚠️ No hay archivos nuevos para procesar en '{CARPETA_RAW}'.")
        return

    for archivo in archivos_csv:
        tabla_destino = archivo.replace('.csv', '').lower()
        ruta_archivo = os.path.join(CARPETA_RAW, archivo)
        ruta_destino = os.path.join(CARPETA_PROCESADOS, archivo)
        
        print(f"⏳ Procesando '{archivo}' hacia la tabla '{tabla_destino}'...")
        
        try:
            # Leer el CSV con Pandas
            df = pd.read_csv(ruta_archivo)
            
            # Usar el administrador de contexto para la conexión
            with obtener_conexion() as conexion:
                df.to_sql(name=tabla_destino, con=conexion, if_exists='append', index=False)
            
            # 4. MOVER EL ARCHIVO SOLO SI SE SUBIÓ CON ÉXITO
            # Si el archivo ya existe en destino, lo sobreescribe
            shutil.move(ruta_archivo, ruta_destino)
                
            print(f"✅ ¡Éxito! {len(df)} registros insertados. Archivo movido a '{CARPETA_PROCESADOS}'.\n")
            
        except Exception as e:
            print(f"❌ Error al procesar '{archivo}'. El archivo se queda en '{CARPETA_RAW}':\n{e}\n")

if __name__ == "__main__":
    print("🚀 Iniciando proceso de carga ETL (Fase Raw)...\n")
    cargar_archivos_raw()
    print("🏁 Proceso finalizado.")
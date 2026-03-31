import os
from sqlalchemy import create_engine
from contextlib import contextmanager
from dotenv import load_dotenv

# Cargar las variables del archivo .env
load_dotenv()

DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT')
DB_NAME = os.getenv('DB_NAME')

# Creamos el motor. El engine administra internamente un "pool" de conexiones
cadena_conexion = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(cadena_conexion)

@contextmanager
def obtener_conexion():
    """
    Función reutilizable que entrega una conexión a la base de datos.
    Al usar engine.begin(), se asegura de:
    1. Iniciar una transacción.
    2. Hacer COMMIT automáticamente si todo sale bien.
    3. Hacer ROLLBACK si ocurre un error.
    4. CERRAR la conexión y devolverla al pool al terminar.
    """
    try:
        with engine.begin() as conexion:
            yield conexion
    except Exception as e:
        print(f"⚠️ Error en la transacción de base de datos. Conexión cerrada y cambios revertidos.\nDetalle: {e}")
        raise e
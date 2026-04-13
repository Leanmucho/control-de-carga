import psycopg2
from psycopg2.extras import RealDictCursor
from config import DB_CONFIG


def get_connection():
    return psycopg2.connect(**DB_CONFIG)


def init_db():
    sql = """
    CREATE TABLE IF NOT EXISTS turnos (
        id UUID PRIMARY KEY,
        fecha_inicio TIMESTAMP NOT NULL,
        fecha_fin TIMESTAMP,
        activo BOOLEAN DEFAULT TRUE
    );

    CREATE TABLE IF NOT EXISTS cargas (
        id UUID PRIMARY KEY,
        turno_id UUID REFERENCES turnos(id),
        fecha TIMESTAMP NOT NULL,
        chofer VARCHAR(100) NOT NULL,
        transporte VARCHAR(100) NOT NULL,
        estado VARCHAR(20) NOT NULL DEFAULT 'en_piso',
        hora_llegada_camion TIMESTAMP,
        hora_inicio_carga TIMESTAMP,
        hora_fin_carga TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS clientes (
        id UUID PRIMARY KEY,
        carga_id UUID REFERENCES cargas(id),
        nombre VARCHAR(100) NOT NULL
    );

    CREATE TABLE IF NOT EXISTS pallets (
        id UUID PRIMARY KEY,
        cliente_id UUID REFERENCES clientes(id),
        cantidad_cajas INTEGER NOT NULL,
        estado VARCHAR(20) NOT NULL DEFAULT 'en_piso',
        hora_carga TIMESTAMP
    );
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()
    print("Base de datos inicializada OK")


if __name__ == "__main__":
    init_db()

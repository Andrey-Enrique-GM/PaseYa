import os
import uuid
import secrets
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import pymysql
from pymysql.cursors import DictCursor
from dotenv import load_dotenv

load_dotenv()

APP_TIMEZONE = os.getenv("APP_TIMEZONE", "America/Hermosillo")



def ahora_local() -> datetime:
    try:
        return datetime.now(ZoneInfo(APP_TIMEZONE))
    except ZoneInfoNotFoundError:
        # Respaldo explícito UTC-7
        return datetime.now(timezone(timedelta(hours=-7)))


def get_connection():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "defaultdb"),
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
        ssl={"ssl": {}},
    )


def init_db():
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ordenes (
                    id VARCHAR(16) PRIMARY KEY,
                    concepto VARCHAR(255) NOT NULL,
                    monto DECIMAL(10, 2) NOT NULL,
                    estatus VARCHAR(20) NOT NULL DEFAULT 'PENDIENTE',
                    referencia_pey VARCHAR(100) UNIQUE,
                    qr_data TEXT,
                    codigo_acceso VARCHAR(32),
                    vigencia_minutos INT NOT NULL DEFAULT 60,
                    creado_en VARCHAR(30) NOT NULL,
                    pagado_en VARCHAR(30),
                    expira_en VARCHAR(20)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
            # Si la tabla ya existía sin esta columna, la agrega sin perder registros
            cursor.execute("""
                SELECT COUNT(*) AS existe
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'ordenes'
                  AND COLUMN_NAME = 'vigencia_minutos';
            """)
            if cursor.fetchone()["existe"] == 0:
                cursor.execute(
                    "ALTER TABLE ordenes ADD COLUMN vigencia_minutos INT NOT NULL DEFAULT 60 AFTER codigo_acceso;"
                )
    finally:
        conn.close()


def _serializar_orden(row: dict | None) -> dict | None:
    if not row:
        return None
    row["monto"] = float(row["monto"])
    return row


def crear_orden(
    concepto: str,
    monto: float,
    referencia_pey: str,
    qr_data: str,
    vigencia_minutos: int = 60,
) -> dict:
    orden_id = str(uuid.uuid4())[:8].upper()
    ahora = ahora_local().strftime("%Y-%m-%dT%H:%M:%S")
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO ordenes (id, concepto, monto, estatus, referencia_pey, qr_data, vigencia_minutos, creado_en)
                VALUES (%s, %s, %s, 'PENDIENTE', %s, %s, %s, %s)
                """,
                (orden_id, concepto, monto, referencia_pey, qr_data, vigencia_minutos, ahora),
            )
    finally:
        conn.close()
    return obtener_orden(orden_id)


def obtener_orden(orden_id: str) -> dict | None:
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM ordenes WHERE id = %s", (orden_id,))
            return _serializar_orden(cursor.fetchone())
    finally:
        conn.close()


def obtener_por_referencia(referencia_pey: str) -> dict | None:
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM ordenes WHERE referencia_pey = %s", (referencia_pey,)
            )
            return _serializar_orden(cursor.fetchone())
    finally:
        conn.close()


def confirmar_pago(orden_id: str) -> dict | None:
    orden = obtener_orden(orden_id)
    if not orden:
        return None

    minutos_validez = int(orden.get("vigencia_minutos") or 60)
    ahora = ahora_local()
    expira = ahora + timedelta(minutes=minutos_validez)
    codigo_acceso = f"PASE-{secrets.token_hex(3).upper()}"

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE ordenes
                SET estatus = 'PAGADO',
                    codigo_acceso = %s,
                    pagado_en = %s,
                    expira_en = %s
                WHERE id = %s
                """,
                (
                    codigo_acceso,
                    ahora.strftime("%Y-%m-%dT%H:%M:%S"),
                    expira.strftime("%H:%M:%S"),
                    orden_id,
                ),
            )
    finally:
        conn.close()
    return obtener_orden(orden_id)


def listar_ordenes() -> list[dict]:
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM ordenes ORDER BY creado_en DESC")
            rows = cursor.fetchall()
            return [_serializar_orden(r) for r in rows]
    finally:
        conn.close()

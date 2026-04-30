import sqlite3
import os

# Two separate databases
FOG_DB_PATH   = os.path.join(os.path.dirname(__file__), "fog_database.db")
CLOUD_DB_PATH = os.path.join(os.path.dirname(__file__), "cloud_database.db")

COLUMNS_READINGS = ["id", "sensor_id", "timestamp", "co2_ppm", "co_ppm", "pm25", "temperature", "humidity", "reason"]
COLUMNS_ALERTS   = ["id", "sensor_id", "timestamp", "alert_type", "value", "threshold", "processed_by"]

READINGS_SCHEMA = """
    CREATE TABLE IF NOT EXISTS readings (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        sensor_id   TEXT,
        timestamp   TEXT,
        co2_ppm     REAL,
        co_ppm      REAL,
        pm25        REAL,
        temperature REAL,
        humidity    REAL,
        reason      TEXT
    )
"""

ALERTS_SCHEMA = """
    CREATE TABLE IF NOT EXISTS alerts (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        sensor_id   TEXT,
        timestamp   TEXT,
        alert_type  TEXT,
        value       REAL,
        threshold   REAL,
        processed_by TEXT
    )
"""



def _connect(db_path):
    return sqlite3.connect(db_path)

def migrate_db(conn):
    cursor = conn.execute("PRAGMA table_info(readings)")
    columns = [row[1] for row in cursor.fetchall()]
    if "reason" not in columns:
        conn.execute("ALTER TABLE readings ADD COLUMN reason TEXT")
        conn.commit()

def init_db():
    for path in [FOG_DB_PATH, CLOUD_DB_PATH]:
        conn = _connect(path)
        c = conn.cursor()
        c.execute(READINGS_SCHEMA)
        c.execute(ALERTS_SCHEMA)
        migrate_db(conn)   # ← add this line
        conn.commit()
        conn.close()


# ── Store functions ───────────────────────────────────────────────────────────
# reason="summary"
def _store_reading_to(db_path, reading, reason="summary"):
    conn = _connect(db_path)
    c = conn.cursor()
    c.execute("""
        INSERT INTO readings (sensor_id, timestamp, co2_ppm, co_ppm, pm25, temperature, humidity, reason)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        reading["sensor_id"], reading["timestamp"],
        reading["co2_ppm"],   reading["co_ppm"],
        reading["pm25"],      reading["temperature"],
        reading["humidity"],  reason  # Use provided reason or default
    ))
    conn.commit()
    conn.close()

def store_fog_reading(reading):
    """Save ALL readings to fog local database."""
    _store_reading_to(FOG_DB_PATH, reading, reason="fog_local")

def store_reading(reading, reason="summary"):
    """Save summarized/every-10th readings to cloud database."""
    _store_reading_to(CLOUD_DB_PATH, reading, reason=reason)

def store_alert(alert):
    """Alerts go to both databases."""
    for path in [FOG_DB_PATH, CLOUD_DB_PATH]:
        conn = _connect(path)
        c = conn.cursor()
        c.execute("""
            INSERT INTO alerts (sensor_id, timestamp, alert_type, value, threshold, processed_by)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            alert["sensor_id"], alert["timestamp"],
            alert["alert_type"], alert["value"],
            alert["threshold"],  alert["processed_by"]
        ))
        conn.commit()
        conn.close()


# ── Read functions ────────────────────────────────────────────────────────────

def _get_readings(db_path, limit):
    conn = _connect(db_path)
    c = conn.cursor()
    c.execute("SELECT * FROM readings ORDER BY id DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(zip(COLUMNS_READINGS, row)) for row in rows]

def _get_alerts(db_path, limit):
    conn = _connect(db_path)
    c = conn.cursor()
    c.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(zip(COLUMNS_ALERTS, row)) for row in rows]

def _count(db_path, table):
    conn = _connect(db_path)
    c = conn.cursor()
    c.execute(f"SELECT COUNT(*) FROM {table}")
    count = c.fetchone()[0]
    conn.close()
    return count

# Fog DB reads
def get_fog_readings(limit=50):
    return _get_readings(FOG_DB_PATH, limit)

def get_fog_alerts(limit=30):
    return _get_alerts(FOG_DB_PATH, limit)

def get_fog_count():
    return _count(FOG_DB_PATH, "readings")

# Cloud DB reads
def get_recent_readings(limit=50):
    return _get_readings(CLOUD_DB_PATH, limit)

def get_recent_alerts(limit=30):
    return _get_alerts(CLOUD_DB_PATH, limit)

def get_cloud_count():
    return _count(CLOUD_DB_PATH, "readings")


# ── Clear functions ───────────────────────────────────────────────────────────

def _clear_db(db_path):
    conn = _connect(db_path)
    c = conn.cursor()
    c.execute("DELETE FROM readings")
    c.execute("DELETE FROM alerts")
    c.execute("DELETE FROM sqlite_sequence WHERE name='readings'")
    c.execute("DELETE FROM sqlite_sequence WHERE name='alerts'")
    conn.commit()
    conn.close()

def clear_all():
    _clear_db(FOG_DB_PATH)
    _clear_db(CLOUD_DB_PATH)


# Initialize both DBs on import
init_db()
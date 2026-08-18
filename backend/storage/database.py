import os
import sqlite3
import tempfile
import json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

DB_PATH = "analysis_storage.db"

def get_db_connection():
    try:
        conn = sqlite3.connect(DB_PATH)
        return conn
    except Exception as e:
        logger.warning(f"[STORAGE] Cannot write to local SQLite DB path ({e}). Falling back to temp directory.")
        try:
            temp_db = os.path.join(tempfile.gettempdir(), "analysis_storage.db")
            conn = sqlite3.connect(temp_db)
            return conn
        except Exception:
            return sqlite3.connect(":memory:")

def init_db():
    try:
        logger.info(f"[STORAGE] Initializing SQLite database...")
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS analysis_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                price REAL,
                risk_score INTEGER,
                risk_level TEXT,
                data_quality_json TEXT,
                result_json TEXT
            )
        """)
        conn.commit()
        conn.close()
    except Exception as e:
        logger.warning(f"[STORAGE] Failed to initialize SQLite database: {e}")

def save_analysis_log(result: Dict[str, Any]):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO analysis_logs (symbol, price, risk_score, risk_level, data_quality_json, result_json)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            result.get("symbol"),
            result.get("current_price"),
            result.get("risk_analysis", {}).get("risk_score"),
            result.get("risk_analysis", {}).get("risk_level"),
            json.dumps(result.get("data_quality", {})),
            json.dumps(result)
        ))
        conn.commit()
        conn.close()
        logger.info(f"[STORAGE] Analysis log saved for {result.get('symbol')}")
    except Exception as e:
        logger.error(f"[STORAGE] Failed to save analysis log: {e}")

def get_latest_analysis_log(symbol: str) -> Optional[Dict[str, Any]]:
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT result_json FROM analysis_logs
            WHERE symbol = ?
            ORDER BY id DESC LIMIT 1
        """, (symbol.upper().strip(),))
        row = cursor.fetchone()
        conn.close()
        if row:
            return json.loads(row[0])
    except Exception as e:
        logger.error(f"[STORAGE] Failed to retrieve log for {symbol}: {e}")
    return None

try:
    init_db()
except Exception as e:
    logger.warning(f"[STORAGE] Module-level init_db warning: {e}")


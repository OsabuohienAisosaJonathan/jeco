"""
database.py — MySQL Connection & Query Helpers
ATM Fraud Detection & Prevention System
"""
import mysql.connector
from mysql.connector import pooling
import os

# ── Connection config ────────────────────────────────────────
DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "127.0.0.1"),
    "port":     int(os.getenv("DB_PORT", 3306)),
    "user":     os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "atm_fraud_db"),
    "charset":  "utf8mb4",
    "autocommit": True,
}

_pool = None


def get_pool():
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="atm_pool",
            pool_size=5,
            **DB_CONFIG
        )
    return _pool


def get_connection():
    return get_pool().get_connection()


def execute_query(sql: str, params: tuple = (), fetchone: bool = False, fetchall: bool = False):
    """Run a parameterised query and return results."""
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        if fetchone:
            return cursor.fetchone()
        if fetchall:
            return cursor.fetchall()
        conn.commit()
        return cursor.lastrowid
    finally:
        cursor.close()
        conn.close()


def execute_many(sql: str, data: list):
    """Bulk insert."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.executemany(sql, data)
        conn.commit()
        return cursor.rowcount
    finally:
        cursor.close()
        conn.close()

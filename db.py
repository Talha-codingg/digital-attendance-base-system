import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

DB_SETTINGS = {
    "dbname": os.environ.get("DB_NAME", "Digital Attendance base system"),
    "user": os.environ.get("DB_USER", "postgres"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "host": os.environ.get("DB_HOST", "localhost"),
    "port": int(os.environ.get("DB_PORT", "5432")),
}


def run_query(sql, params=(), fetch=False):
    conn = psycopg2.connect(**DB_SETTINGS)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(sql, params)
            if fetch:
                return cur.fetchall()
    finally:
        conn.close()

"""Database access."""
import psycopg
from psycopg.rows import dict_row

from . import config


def connect():
    return psycopg.connect(config.DATABASE_URL, row_factory=dict_row, autocommit=True)


def query(sql, params=None):
    with connect() as conn:
        return conn.execute(sql, params).fetchall()


def query_one(sql, params=None):
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=None):
    with connect() as conn:
        cur = conn.execute(sql, params)
        try:
            return cur.fetchone()
        except psycopg.ProgrammingError:
            return None

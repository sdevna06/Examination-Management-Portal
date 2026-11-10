"""SQLite helpers. The database is created programmatically by init_db()."""
import sqlite3
from contextlib import contextmanager
from flask import g
from werkzeug.security import generate_password_hash
import config

from models import SCHEMA


def connect():
    # isolation_level=None -> autocommit; explicit transactions via transaction()
    conn = sqlite3.connect(config.DB_PATH, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(_=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise


def rows(db, sql, args=()):
    return [dict(r) for r in db.execute(sql, args).fetchall()]


def one(db, sql, args=()):
    r = db.execute(sql, args).fetchone()
    return dict(r) if r else None


def init_db():
    """Create all tables and the single Admin account (idempotent)."""
    db = connect()
    db.executescript(SCHEMA)
    if not one(db, "SELECT id FROM users WHERE role='admin'"):
        db.execute(
            "INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'admin')",
            (config.ADMIN_NAME, config.ADMIN_EMAIL, generate_password_hash(config.ADMIN_PASSWORD)),
        )
    db.close()

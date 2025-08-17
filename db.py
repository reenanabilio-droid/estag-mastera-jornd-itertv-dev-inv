import os
import json
from datetime import datetime

from sqlalchemy import create_engine, text

def get_engine():
    # Prefer Streamlit secrets, then env var, else fallback SQLite
    db_url = None
    try:
        import streamlit as st
        if hasattr(st, "secrets") and "DATABASE_URL" in st.secrets:
            db_url = st.secrets["DATABASE_URL"]
    except Exception:
        pass
    if not db_url:
        db_url = os.getenv("DATABASE_URL")
    if not db_url:
        # Local fallback to SQLite (dev only)
        db_url = "sqlite:///local.db"
    # For Postgres on SQLAlchemy 2.x ensure psycopg driver is used
    engine = create_engine(db_url, pool_pre_ping=True)
    return engine

def ensure_schema(engine):
    with engine.begin() as conn:
        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS interactions (
            id SERIAL PRIMARY KEY,
            session_id VARCHAR(64) NOT NULL,
            ts TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            action TEXT NOT NULL,
            payload JSON
        );
        """))
        conn.execute(text("""
        CREATE TABLE IF NOT EXISTS queries (
            id SERIAL PRIMARY KEY,
            session_id VARCHAR(64) NOT NULL,
            query TEXT NOT NULL,
            source TEXT NOT NULL,
            n_results INTEGER NOT NULL,
            ts TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """))

def log_event(engine, session_id: str, action: str, payload: dict):
    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO interactions (session_id, action, payload) VALUES (:s, :a, :p)"
        ), {"s": session_id, "a": action, "p": json.dumps(payload or {})})

def upsert_query(engine, session_id: str, query: str, source: str, n_results: int):
    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO queries (session_id, query, source, n_results) VALUES (:s, :q, :src, :n)"
        ), {"s": session_id, "q": query, "src": source, "n": n_results})

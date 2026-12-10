"""SQLite storage for user-owned data (standard library sqlite3, no ORM needed).

Careers, skills, learning resources and interview questions live in data/*.json and are read through
services.data_loader. Only data that belongs to a student is stored in the database.
Every user-owned table has a user_id column and every query in core/workflow.py filters by it.
"""
import os
import sqlite3
import threading

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB = os.environ.get("SKILLCOACH_DB", os.path.join(BASE_DIR, "skillcoach.db"))

_lock = threading.RLock()
_state = {"path": DEFAULT_DB, "conn": None}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    study_hours_per_week INTEGER NOT NULL DEFAULT 8,
    target_career TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS resumes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    original_filename TEXT NOT NULL,
    stored_filename TEXT NOT NULL,
    file_ext TEXT NOT NULL,
    file_size INTEGER NOT NULL DEFAULT 0,
    extracted_text TEXT NOT NULL DEFAULT '',
    info_json TEXT NOT NULL DEFAULT '{}',
    uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_resumes_user ON resumes(user_id);
CREATE TABLE IF NOT EXISTS extracted_skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resume_id INTEGER NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Other',
    level TEXT NOT NULL DEFAULT 'standard',
    confidence REAL NOT NULL DEFAULT 1.0,
    mentions INTEGER NOT NULL DEFAULT 1,
    sources_json TEXT NOT NULL DEFAULT '[]',
    evidence TEXT NOT NULL DEFAULT '',
    user_added INTEGER NOT NULL DEFAULT 0,
    UNIQUE (resume_id, name)
);
CREATE TABLE IF NOT EXISTS skill_gap_analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    resume_id INTEGER NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    career_name TEXT NOT NULL,
    score REAL NOT NULL,
    base_score REAL NOT NULL DEFAULT 0,
    evidence_bonus REAL NOT NULL DEFAULT 0,
    category TEXT NOT NULL,
    existing_count INTEGER NOT NULL DEFAULT 0,
    partial_count INTEGER NOT NULL DEFAULT 0,
    missing_count INTEGER NOT NULL DEFAULT 0,
    items_json TEXT NOT NULL,
    recommendations_json TEXT NOT NULL DEFAULT '[]',
    career_fit_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_analyses_user ON skill_gap_analyses(user_id);
CREATE TABLE IF NOT EXISTS roadmaps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    analysis_id INTEGER NOT NULL REFERENCES skill_gap_analyses(id) ON DELETE CASCADE,
    hours_per_week INTEGER NOT NULL DEFAULT 8,
    total_weeks INTEGER NOT NULL DEFAULT 0,
    total_hours INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS roadmap_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    roadmap_id INTEGER NOT NULL REFERENCES roadmaps(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    task_order INTEGER NOT NULL DEFAULT 0,
    skill TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    priority TEXT NOT NULL DEFAULT 'Medium',
    estimated_hours INTEGER NOT NULL DEFAULT 10,
    week_label TEXT NOT NULL DEFAULT '',
    resource_title TEXT NOT NULL DEFAULT '',
    resource_platform TEXT NOT NULL DEFAULT '',
    resource_url TEXT NOT NULL DEFAULT '',
    completed INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT
);
CREATE TABLE IF NOT EXISTS user_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    ref_id INTEGER NOT NULL,
    completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, kind, ref_id)
);
CREATE TABLE IF NOT EXISTS contact_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def init(path=None):
    """Open (or create) the database and make sure all tables exist. Safe to call repeatedly."""
    with _lock:
        if _state["conn"] is not None:
            _state["conn"].close()
        _state["path"] = path or DEFAULT_DB
        conn = sqlite3.connect(_state["path"], check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA)
        conn.commit()
        _state["conn"] = conn
    return _state["path"]


def _conn():
    if _state["conn"] is None:
        init()
    return _state["conn"]


def query(sql, params=()):
    """Run a SELECT and return a list of dict rows."""
    with _lock:
        return [dict(r) for r in _conn().execute(sql, params).fetchall()]


def query_one(sql, params=()):
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    """Run INSERT/UPDATE/DELETE, commit, and return the last inserted row id."""
    with _lock:
        cur = _conn().execute(sql, params)
        _conn().commit()
        return cur.lastrowid


def executemany(sql, rows):
    with _lock:
        _conn().executemany(sql, rows)
        _conn().commit()

import hmac
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    lat REAL NOT NULL,
    lng REAL NOT NULL,
    posters INTEGER NOT NULL,
    category TEXT NOT NULL,
    nickname TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS nicknames (
    name_key TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    token_hash TEXT NOT NULL
);
"""

FIELDS = "id, created_at, lat, lng, posters, category, nickname"


def connect(path):
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init(conn):
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)


def claim_nickname(conn, name, key, token_hash):
    """Return the nickname as it was first written, or None if another device owns it."""
    conn.execute("INSERT OR IGNORE INTO nicknames VALUES (?, ?, ?)", (key, name, token_hash))
    row = conn.execute("SELECT name, token_hash FROM nicknames WHERE name_key = ?", (key,)).fetchone()
    return row["name"] if hmac.compare_digest(row["token_hash"], token_hash) else None


def owner_token_hash(conn, key):
    return conn.execute("SELECT token_hash FROM nicknames WHERE name_key = ?", (key,)).fetchone()["token_hash"]


def add_report(conn, report):
    conn.execute(
        f"INSERT INTO reports ({FIELDS}) VALUES (:id, :created_at, :lat, :lng, :posters, :category, :nickname)",
        report,
    )


def list_reports(conn, category=None):
    if category:
        rows = conn.execute(f"SELECT {FIELDS} FROM reports WHERE category = ? ORDER BY created_at", (category,))
    else:
        rows = conn.execute(f"SELECT {FIELDS} FROM reports ORDER BY created_at")
    return [dict(row) for row in rows]


def get_report(conn, report_id):
    row = conn.execute(f"SELECT {FIELDS} FROM reports WHERE id = ?", (report_id,)).fetchone()
    return dict(row) if row else None


def delete_report(conn, report_id):
    conn.execute("DELETE FROM reports WHERE id = ?", (report_id,))

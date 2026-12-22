import os
import sqlite3
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
DB_PATH = os.getenv("DATABASE_PATH", str(Path(__file__).resolve().parents[1] / "health_tracker.db"))

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
 password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','user','viewer')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS profiles (
 user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 full_name TEXT DEFAULT '', birth_date TEXT DEFAULT '', sex TEXT DEFAULT '',
 height_cm REAL, medical_history TEXT DEFAULT '', health_goals TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS metrics (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 metric TEXT NOT NULL, value REAL, secondary_value REAL, unit TEXT NOT NULL,
 measured_at TEXT NOT NULL, note TEXT DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_metrics_user_time ON metrics(user_id, measured_at);
CREATE TABLE IF NOT EXISTS thresholds (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 metric TEXT NOT NULL, min_value REAL, max_value REAL, min_secondary REAL, max_secondary REAL, sudden_change_pct REAL DEFAULT 20,
 source_name TEXT NOT NULL, source_url TEXT NOT NULL, context TEXT DEFAULT '',
 UNIQUE(user_id, metric)
);
CREATE TABLE IF NOT EXISTS alerts (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 metric TEXT NOT NULL, metric_id INTEGER, alert_type TEXT NOT NULL, message TEXT NOT NULL,
 severity TEXT NOT NULL DEFAULT 'warning', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 acknowledged INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS reminders (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 reminder_type TEXT NOT NULL, title TEXT NOT NULL, due_at TEXT NOT NULL, repeat_rule TEXT DEFAULT 'none',
 active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS metric_goals (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 metric TEXT NOT NULL, target_value REAL NOT NULL, unit TEXT NOT NULL DEFAULT '',
 UNIQUE(user_id, metric)
);
CREATE TABLE IF NOT EXISTS chat_sessions (
 id TEXT PRIMARY KEY, owner_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
 age INTEGER NOT NULL, sex TEXT NOT NULL, state_json TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS appointments (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 specialty TEXT NOT NULL, preferred_at TEXT NOT NULL, reason TEXT NOT NULL, note TEXT DEFAULT '',
 doctor_name TEXT DEFAULT '', location TEXT DEFAULT '', remind_before_minutes INTEGER NOT NULL DEFAULT 60,
 status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS medications (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 name TEXT NOT NULL, dose TEXT NOT NULL DEFAULT '', instructions TEXT DEFAULT '', schedule_times TEXT NOT NULL,
 start_date TEXT NOT NULL, end_date TEXT DEFAULT '', repeat_rule TEXT NOT NULL DEFAULT 'daily',
 notes TEXT DEFAULT '', active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS medication_logs (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 medication_id INTEGER NOT NULL REFERENCES medications(id) ON DELETE CASCADE,
 taken_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'taken',
 scheduled_for TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS shares (
 id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 viewer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 scope TEXT NOT NULL DEFAULT 'metrics', consented_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 revoked_at TEXT, UNIQUE(owner_id, viewer_id, scope)
);
"""

def connect():
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.executescript(SCHEMA)
        # Migrate databases created by earlier project versions without losing data.
        for table, column, declaration in (
            ("users", "email", "TEXT NOT NULL DEFAULT ''"),
            ("users", "token_version", "INTEGER NOT NULL DEFAULT 0"),
            ("shares", "expires_at", "TEXT"),
        ):
            if column not in {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {declaration}")
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(thresholds)")}
        if "min_secondary" not in columns:
            conn.execute("ALTER TABLE thresholds ADD COLUMN min_secondary REAL")
        if "max_secondary" not in columns:
            conn.execute("ALTER TABLE thresholds ADD COLUMN max_secondary REAL")
        medication_columns = {row["name"] for row in conn.execute("PRAGMA table_info(medications)")}
        if "dose" not in medication_columns:
            conn.execute("ALTER TABLE medications ADD COLUMN dose TEXT NOT NULL DEFAULT ''")
        log_columns = {row["name"] for row in conn.execute("PRAGMA table_info(medication_logs)")}
        for column, declaration in (
            ("status", "TEXT NOT NULL DEFAULT 'taken'"),
            ("scheduled_for", "TEXT NOT NULL DEFAULT ''"),
            ("note", "TEXT NOT NULL DEFAULT ''"),
        ):
            if column not in log_columns:
                conn.execute(f"ALTER TABLE medication_logs ADD COLUMN {column} {declaration}")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_medication_log_occurrence ON medication_logs(user_id, medication_id, scheduled_for) WHERE scheduled_for <> ''")
        appointment_columns = {row["name"] for row in conn.execute("PRAGMA table_info(appointments)")}
        for column, declaration in (
            ("doctor_name", "TEXT DEFAULT ''"),
            ("location", "TEXT DEFAULT ''"),
            ("remind_before_minutes", "INTEGER NOT NULL DEFAULT 60"),
            ("reminder_sent_at", "TEXT"),
        ):
            if column not in appointment_columns:
                conn.execute(f"ALTER TABLE appointments ADD COLUMN {column} {declaration}")

def rowdict(row):
    return dict(row) if row else None

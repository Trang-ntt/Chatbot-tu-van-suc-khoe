import sqlite3
from datetime import datetime, timedelta, timezone

from app import reminder_scheduler


def test_dispatch_due_one_time_and_daily_reminders(monkeypatch, tmp_path):
    db_path = tmp_path / "reminders.db"
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.executescript("""
        CREATE TABLE reminders (
            id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT,
            due_at TEXT, repeat_rule TEXT, active INTEGER
        );
        CREATE TABLE appointments (
            id INTEGER PRIMARY KEY, user_id INTEGER, specialty TEXT,
            preferred_at TEXT, doctor_name TEXT, location TEXT,
            remind_before_minutes INTEGER, status TEXT, reminder_sent_at TEXT
        );
        CREATE TABLE alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            metric TEXT NOT NULL, metric_id INTEGER, alert_type TEXT NOT NULL,
            message TEXT NOT NULL, severity TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, acknowledged INTEGER DEFAULT 0
        );
    """)
    now = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
    connection.execute(
        "INSERT INTO reminders VALUES(1, 7, 'Đo chỉ số', ?, 'none', 1)",
        ((now - timedelta(minutes=1)).isoformat(),),
    )
    connection.execute(
        "INSERT INTO reminders VALUES(2, 8, 'Vận động nhẹ', ?, 'daily', 1)",
        ((now - timedelta(days=1)).isoformat(),),
    )
    connection.execute(
        "INSERT INTO appointments VALUES(3, 9, 'Khám tổng quát', ?, 'Bác sĩ A', '', 30, 'pending', NULL)",
        ((now + timedelta(minutes=10)).isoformat(),),
    )
    connection.commit()

    def connect_test_db():
        db = sqlite3.connect(db_path)
        db.row_factory = sqlite3.Row
        return db

    monkeypatch.setattr(reminder_scheduler, "connect", connect_test_db)
    reminder_scheduler.dispatch_due_reminders(now)

    check = sqlite3.connect(db_path)
    alerts = check.execute("SELECT user_id,message FROM alerts ORDER BY user_id").fetchall()
    assert alerts == [
        (7, "Đến giờ nhắc: Đo chỉ số"),
        (8, "Đến giờ nhắc: Vận động nhẹ"),
        (9, "Sắp đến lịch hẹn: Bác sĩ A"),
    ]
    states = check.execute("SELECT id,due_at,active FROM reminders ORDER BY id").fetchall()
    assert states[0][2] == 0
    assert states[1][2] == 1
    assert datetime.fromisoformat(states[1][1]) == now + timedelta(days=1)
    sent = check.execute("SELECT reminder_sent_at FROM appointments WHERE id=3").fetchone()[0]
    assert datetime.fromisoformat(sent) == now
    check.close()
    connection.close()

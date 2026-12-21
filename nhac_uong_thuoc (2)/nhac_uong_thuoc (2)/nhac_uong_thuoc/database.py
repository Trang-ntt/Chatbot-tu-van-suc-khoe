import sqlite3
from datetime import datetime, timedelta

DB_NAME = "medicines.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # 1. Bảng hồ sơ người dùng (Mới)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_profile (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            full_name TEXT DEFAULT 'Người dùng',
            age INTEGER,
            gender TEXT,
            blood_type TEXT,
            allergies TEXT,
            medical_conditions TEXT,
            emergency_contact TEXT
        )
    """)
    cursor.execute("INSERT OR IGNORE INTO user_profile (id, full_name) VALUES (1, 'Bệnh nhân')")

    # 2. Bảng thuốc (Bổ sung ngày bắt đầu, số ngày uống, ngày kết thúc)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            dosage TEXT,
            time_of_day TEXT,
            start_date TEXT,
            duration_days INTEGER DEFAULT 7,
            end_date TEXT,
            notes TEXT,
            image_path TEXT,
            status TEXT DEFAULT 'pending'
        )
    """)

    # Tự động thêm cột nếu DB cũ chưa có
    existing_cols = [row[1] for row in cursor.execute("PRAGMA table_info(medicines)").fetchall()]
    new_cols = {
        "start_date": "TEXT",
        "duration_days": "INTEGER DEFAULT 7",
        "end_date": "TEXT"
    }
    for col, col_type in new_cols.items():
        if col not in existing_cols:
            cursor.execute(f"ALTER TABLE medicines ADD COLUMN {col} {col_type}")

    # 3. Bảng lịch sử điểm danh theo từng ngày (Mới - phục vụ hiển thị trên Lịch)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS intake_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER,
            log_date TEXT,
            status TEXT DEFAULT 'taken',
            proof_path TEXT,
            UNIQUE(medicine_id, log_date)
        )
    """)

    conn.commit()
    conn.close()

def get_profile():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    profile = conn.execute("SELECT * FROM user_profile WHERE id = 1").fetchone()
    conn.close()
    return dict(profile) if profile else {}

def update_profile(data):
    conn = sqlite3.connect(DB_NAME)
    conn.execute("""
        UPDATE user_profile
        SET full_name = ?, age = ?, gender = ?, blood_type = ?,
            allergies = ?, medical_conditions = ?, emergency_contact = ?
        WHERE id = 1
    """, (
        data.get("full_name"), data.get("age"), data.get("gender"),
        data.get("blood_type"), data.get("allergies"),
        data.get("medical_conditions"), data.get("emergency_contact")
    ))
    conn.commit()
    conn.close()
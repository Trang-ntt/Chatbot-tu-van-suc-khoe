"""Kiểm tra sao lưu/khôi phục SQLite bằng dữ liệu giả lập."""
import sqlite3
import subprocess
import sys
from pathlib import Path


def test_backup_and_restore_round_trip(tmp_path):
    project_dir = Path(__file__).resolve().parents[1]
    script = project_dir / "scripts" / "backup_db.py"
    source = tmp_path / "source.db"
    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"

    with sqlite3.connect(source) as db:
        db.execute(
            "CREATE TABLE demo_records (id INTEGER PRIMARY KEY, label TEXT NOT NULL)"
        )
        db.executemany(
            "INSERT INTO demo_records(label) VALUES (?)",
            [("ban_ghi_gia_lap_1",), ("ban_ghi_gia_lap_2",)],
        )

    subprocess.run(
        [sys.executable, str(script), str(source), str(backup)],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, str(script), str(backup), str(restored)],
        check=True,
        capture_output=True,
        text=True,
    )

    with sqlite3.connect(restored) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute(
            "SELECT label FROM demo_records ORDER BY id"
        ).fetchall() == [("ban_ghi_gia_lap_1",), ("ban_ghi_gia_lap_2",)]

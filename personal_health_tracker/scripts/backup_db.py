"""Sao lưu hoặc khôi phục SQLite an toàn.

Sao lưu:    python scripts/backup_db.py health_tracker.db backup.db
Khôi phục:  dừng ứng dụng, rồi python scripts/backup_db.py backup.db health_tracker.db
"""
import sqlite3
import sys
from pathlib import Path


def copy_database(source: str, target: str) -> None:
    if not Path(source).is_file():
        raise SystemExit(f"Không tìm thấy file nguồn: {source}")
    src, dst = sqlite3.connect(source), sqlite3.connect(target)
    try:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise SystemExit("Bản sao không toàn vẹn.")
    finally:
        src.close()
        dst.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    copy_database(sys.argv[1], sys.argv[2])
    print("Xong:", sys.argv[2])

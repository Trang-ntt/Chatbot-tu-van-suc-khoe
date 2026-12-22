"""Medication CRUD, reminders and intake history, isolated from integrated.py."""
import json
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .db import connect
from .deps import only_user

router = APIRouter()
ALLOWED_REPEAT = {"daily", "weekly", "once"}
ALLOWED_STATUS = {"taken", "not_taken", "missed"}


class MedicationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    dose: str = Field(default="", max_length=160)
    instructions: str = Field(default="", max_length=500)
    schedule_times: list[str] = Field(min_length=1, max_length=8)
    start_date: str
    end_date: str = ""
    repeat_rule: str = "daily"
    notes: str = Field(default="", max_length=500)


class MedicationLogRequest(BaseModel):
    status: str
    scheduled_for: str = ""
    note: str = Field(default="", max_length=500)


def validate_medication(x: MedicationRequest):
    try:
        start = date.fromisoformat(x.start_date)
        end = date.fromisoformat(x.end_date) if x.end_date else None
    except ValueError:
        raise HTTPException(400, "Ngày bắt đầu/kết thúc phải theo định dạng YYYY-MM-DD.")
    if end and end < start:
        raise HTTPException(400, "Ngày kết thúc không thể trước ngày bắt đầu.")
    if x.repeat_rule not in ALLOWED_REPEAT:
        raise HTTPException(400, "Chu kỳ nhắc không hợp lệ.")
    times = []
    for value in x.schedule_times:
        try:
            parsed = datetime.strptime(value, "%H:%M")
        except (TypeError, ValueError):
            raise HTTPException(400, "Giờ nhắc phải theo dạng HH:MM.")
        if parsed.strftime("%H:%M") != value:
            raise HTTPException(400, "Giờ nhắc phải theo dạng HH:MM.")
        if value not in times:
            times.append(value)
    return start, end, times


def owned_medication(db, medication_id: int, user_id: int, active_only=False):
    sql = "SELECT * FROM medications WHERE id=? AND user_id=?"
    if active_only:
        sql += " AND active=1"
    row = db.execute(sql, (medication_id, user_id)).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy lịch thuốc.")
    return row


@router.get("/api/medications")
def list_medications(u=Depends(only_user)):
    with connect() as db:
        return [dict(r) for r in db.execute(
            "SELECT * FROM medications WHERE user_id=? AND active=1 ORDER BY start_date,name",
            (u["id"],)
        ).fetchall()]


@router.post("/api/medications")
def add_medication(x: MedicationRequest, u=Depends(only_user)):
    validate_medication(x)
    times = list(dict.fromkeys(x.schedule_times))
    with connect() as db:
        cur = db.execute(
            """INSERT INTO medications(
                user_id,name,dose,instructions,schedule_times,start_date,end_date,repeat_rule,notes
            ) VALUES(?,?,?,?,?,?,?,?,?)""",
            (u["id"], x.name.strip(), x.dose.strip(), x.instructions.strip(), json.dumps(times),
             x.start_date, x.end_date, x.repeat_rule, x.notes.strip())
        )
    return {"id": cur.lastrowid, "message": "Đã thêm lịch thuốc. Hãy nhập liều và giờ đúng theo đơn/chỉ dẫn y tế."}


@router.put("/api/medications/{medication_id}")
def update_medication(medication_id: int, x: MedicationRequest, u=Depends(only_user)):
    validate_medication(x)
    times = list(dict.fromkeys(x.schedule_times))
    with connect() as db:
        owned_medication(db, medication_id, u["id"], active_only=True)
        db.execute(
            """UPDATE medications SET name=?,dose=?,instructions=?,schedule_times=?,
               start_date=?,end_date=?,repeat_rule=?,notes=? WHERE id=? AND user_id=? AND active=1""",
            (x.name.strip(), x.dose.strip(), x.instructions.strip(), json.dumps(times),
             x.start_date, x.end_date, x.repeat_rule, x.notes.strip(), medication_id, u["id"])
        )
    return {"message": "Đã cập nhật thông tin thuốc."}


@router.delete("/api/medications/{medication_id}")
def deactivate_medication(medication_id: int, u=Depends(only_user)):
    with connect() as db:
        cur = db.execute("UPDATE medications SET active=0 WHERE id=? AND user_id=? AND active=1",
                         (medication_id, u["id"]))
    if not cur.rowcount:
        raise HTTPException(404, "Không tìm thấy lịch thuốc đang hoạt động.")
    return {"message": "Đã tắt lịch thuốc; lịch sử uống vẫn được giữ."}


@router.get("/api/medications/due")
def due_medications(local_time: Optional[str] = None, u=Depends(only_user)):
    try:
        now = datetime.fromisoformat(local_time) if local_time else datetime.now()
    except ValueError:
        raise HTTPException(400, "Thời gian thiết bị phải theo định dạng YYYY-MM-DDTHH:MM.")
    today, clock = now.date().isoformat(), now.strftime("%H:%M")
    with connect() as db:
        rows = db.execute(
            """SELECT * FROM medications WHERE user_id=? AND active=1 AND start_date<=?
               AND (end_date='' OR end_date IS NULL OR end_date>=?)""",
            (u["id"], today, today)
        ).fetchall()
        due = []
        for row in rows:
            start_day = date.fromisoformat(row["start_date"])
            valid_day = (row["repeat_rule"] != "weekly" or now.weekday() == start_day.weekday())
            valid_day = valid_day and (row["repeat_rule"] != "once" or row["start_date"] == today)
            if not valid_day:
                continue
            for scheduled in json.loads(row["schedule_times"]):
                if scheduled != clock:
                    continue
                occurrence = f"{today}T{scheduled}"
                logged = db.execute(
                    "SELECT id FROM medication_logs WHERE user_id=? AND medication_id=? AND scheduled_for=?",
                    (u["id"], row["id"], occurrence)
                ).fetchone()
                if not logged:
                    due.append({"id": row["id"], "name": row["name"], "dose": row["dose"],
                                "time": scheduled, "scheduled_for": occurrence,
                                "instructions": row["instructions"]})
    return due


@router.post("/api/medications/{medication_id}/logs")
def record_medication_log(medication_id: int, x: MedicationLogRequest, u=Depends(only_user)):
    if x.status not in ALLOWED_STATUS:
        raise HTTPException(400, "Trạng thái phải là taken, not_taken hoặc missed.")
    scheduled_for = x.scheduled_for.strip() or datetime.now().strftime("%Y-%m-%dT%H:%M")
    try:
        datetime.strptime(scheduled_for, "%Y-%m-%dT%H:%M")
    except ValueError:
        raise HTTPException(400, "scheduled_for phải theo định dạng YYYY-MM-DDTHH:MM.")
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    with connect() as db:
        owned_medication(db, medication_id, u["id"], active_only=True)
        existing = db.execute(
            "SELECT id FROM medication_logs WHERE user_id=? AND medication_id=? AND scheduled_for=?",
            (u["id"], medication_id, scheduled_for)
        ).fetchone()
        if existing:
            db.execute("UPDATE medication_logs SET status=?,taken_at=?,note=? WHERE id=? AND user_id=?",
                       (x.status, now, x.note.strip(), existing["id"], u["id"]))
        else:
            db.execute(
                """INSERT INTO medication_logs(user_id,medication_id,taken_at,status,scheduled_for,note)
                   VALUES(?,?,?,?,?,?)""",
                (u["id"], medication_id, now, x.status, scheduled_for, x.note.strip())
            )
    label = {"taken": "đã uống", "not_taken": "chưa uống", "missed": "bỏ lỡ"}[x.status]
    return {"message": f"Đã ghi nhận trạng thái: {label}."}


@router.post("/api/medications/{medication_id}/taken")
def mark_medication_taken(medication_id: int, u=Depends(only_user)):
    return record_medication_log(medication_id, MedicationLogRequest(status="taken"), u)


@router.get("/api/medications/{medication_id}/logs")
def medication_logs(medication_id: int, u=Depends(only_user)):
    with connect() as db:
        owned_medication(db, medication_id, u["id"])
        return [dict(row) for row in db.execute(
            """SELECT id,taken_at,status,scheduled_for,note FROM medication_logs
               WHERE medication_id=? AND user_id=? ORDER BY scheduled_for DESC,id DESC LIMIT 200""",
            (medication_id, u["id"])
        ).fetchall()]

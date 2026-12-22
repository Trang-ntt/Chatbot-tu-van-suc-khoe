"""Appointment requests and browser reminder scheduling, isolated from the symptom/medication router."""
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .db import connect
from .deps import only_user

router = APIRouter()


class AppointmentRequest(BaseModel):
    specialty: str = Field(min_length=2, max_length=100)
    preferred_at: str
    reason: str = Field(min_length=3, max_length=1000)
    note: str = Field(default="", max_length=1000)
    doctor_name: str = Field(default="", max_length=160)
    location: str = Field(default="", max_length=240)
    remind_before_minutes: int = Field(default=60, ge=0, le=10080)


def _require_doctor_or_location(x: AppointmentRequest) -> None:
    if not x.doctor_name.strip() and not x.location.strip():
        raise HTTPException(400, "Hãy nhập tên bác sĩ hoặc cơ sở khám mong muốn.")


def _parse_datetime(value: str, field_label: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        raise HTTPException(400, f"{field_label} phải theo định dạng ISO 8601.")
    # A timezone-less value is interpreted as UTC for backward compatibility.
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


@router.get("/api/appointments")
def list_appointments(u=Depends(only_user)):
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM appointments WHERE user_id=? ORDER BY preferred_at DESC, id DESC",
            (u["id"],)
        ).fetchall()
    return [dict(row) for row in rows]


@router.post("/api/appointments")
def request_appointment(x: AppointmentRequest, u=Depends(only_user)):
    _require_doctor_or_location(x)
    doctor_name = x.doctor_name.strip()
    location = x.location.strip()
    scheduled = _parse_datetime(x.preferred_at, "Thời gian khám")
    if scheduled <= datetime.now(timezone.utc):
        raise HTTPException(400, "Hãy chọn thời gian khám trong tương lai.")
    # Persist a normalized, timezone-aware timestamp to make reminder comparisons stable.
    preferred_at = scheduled.isoformat()
    with connect() as db:
        cur = db.execute(
            """INSERT INTO appointments(
                user_id,specialty,preferred_at,reason,note,doctor_name,location,
                remind_before_minutes,status
            ) VALUES(?,?,?,?,?,?,?,?, 'pending')""",
            (u["id"], x.specialty.strip(), preferred_at, x.reason.strip(), x.note.strip(),
             doctor_name, location, x.remind_before_minutes)
        )
    return {
        "id": cur.lastrowid,
        "status": "pending",
        "message": "Đã lưu yêu cầu khám. Đây là yêu cầu mô phỏng, chưa phải lịch hẹn được cơ sở y tế xác nhận."
    }


@router.get("/api/appointments/due")
def due_appointments(local_time: Optional[str] = None, u=Depends(only_user)):
    now = _parse_datetime(local_time, "Thời gian thiết bị") if local_time else datetime.now(timezone.utc)
    with connect() as db:
        rows = db.execute(
            """SELECT id,specialty,preferred_at,doctor_name,location,reason,remind_before_minutes
               FROM appointments WHERE user_id=? AND status='pending'""",
            (u["id"],)
        ).fetchall()
    due = []
    for row in rows:
        try:
            scheduled = _parse_datetime(row["preferred_at"], "Thời gian khám")
        except HTTPException:
            continue
        minutes_until = (scheduled - now).total_seconds() / 60
        if 0 <= minutes_until <= row["remind_before_minutes"]:
            due.append({**dict(row), "minutes_until": max(0, int(minutes_until))})
    return due


@router.put("/api/appointments/{appointment_id}")
def update_appointment(appointment_id: int, x: AppointmentRequest, u=Depends(only_user)):
    _require_doctor_or_location(x)
    scheduled = _parse_datetime(x.preferred_at, "Thời gian khám")
    if scheduled <= datetime.now(timezone.utc):
        raise HTTPException(400, "Hãy chọn thời gian khám trong tương lai.")
    with connect() as db:
        cur = db.execute(
            """UPDATE appointments SET specialty=?,preferred_at=?,reason=?,note=?,doctor_name=?,
               location=?,remind_before_minutes=? WHERE id=? AND user_id=? AND status='pending'""",
            (x.specialty.strip(), scheduled.isoformat(), x.reason.strip(), x.note.strip(),
             x.doctor_name.strip(), x.location.strip(), x.remind_before_minutes,
             appointment_id, u["id"])
        )
    if not cur.rowcount:
        raise HTTPException(404, "Không tìm thấy yêu cầu đang chờ hoặc bạn không có quyền sửa.")
    return {"message": "Đã cập nhật lịch hẹn."}


@router.delete("/api/appointments/{appointment_id}")
def cancel_appointment(appointment_id: int, u=Depends(only_user)):
    with connect() as db:
        cur = db.execute(
            """UPDATE appointments SET status='cancelled'
               WHERE id=? AND user_id=? AND status='pending'""",
            (appointment_id, u["id"])
        )
    if not cur.rowcount:
        raise HTTPException(404, "Không tìm thấy yêu cầu đang chờ hoặc bạn không có quyền hủy.")
    return {"message": "Đã hủy yêu cầu đặt lịch khám.", "status": "cancelled"}

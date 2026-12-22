"""Persist due reminders as alerts, even when no browser session is open."""
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.background import BackgroundScheduler

from .db import connect

_scheduler = None


def dispatch_due_reminders(now=None):
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    with connect() as db:
        # Serialize concurrent scheduler instances to avoid duplicate alerts.
        db.execute("BEGIN IMMEDIATE")
        rows = db.execute(
            "SELECT id,user_id,title,due_at,repeat_rule FROM reminders WHERE active=1"
        ).fetchall()
        for row in rows:
            try:
                due = datetime.fromisoformat(row["due_at"].replace("Z", "+00:00"))
                if due.tzinfo is None:
                    due = due.replace(tzinfo=timezone.utc)
                due = due.astimezone(timezone.utc)
            except (TypeError, ValueError, AttributeError):
                continue
            if due > now:
                continue

            db.execute(
                "INSERT INTO alerts(user_id,metric,metric_id,alert_type,message,severity) "
                "VALUES(?, 'reminder', NULL, 'reminder', ?, 'info')",
                (row["user_id"], "Đến giờ nhắc: " + row["title"]),
            )
            rule = row["repeat_rule"]
            if rule in ("daily", "weekly"):
                step = timedelta(days=1 if rule == "daily" else 7)
                next_due = due + step
                while next_due <= now:
                    next_due += step
                db.execute(
                    "UPDATE reminders SET due_at=? WHERE id=?",
                    (next_due.isoformat(), row["id"]),
                )
            else:
                db.execute("UPDATE reminders SET active=0 WHERE id=?", (row["id"],))

        appointments = db.execute(
            "SELECT id,user_id,specialty,preferred_at,doctor_name,location,remind_before_minutes "
            "FROM appointments WHERE status='pending' AND reminder_sent_at IS NULL"
        ).fetchall()
        for appointment in appointments:
            try:
                scheduled = datetime.fromisoformat(appointment["preferred_at"].replace("Z", "+00:00"))
                if scheduled.tzinfo is None:
                    scheduled = scheduled.replace(tzinfo=timezone.utc)
                scheduled = scheduled.astimezone(timezone.utc)
            except (TypeError, ValueError, AttributeError):
                continue
            notify_at = scheduled - timedelta(minutes=appointment["remind_before_minutes"])
            if notify_at <= now < scheduled:
                place = appointment["doctor_name"] or appointment["location"] or appointment["specialty"]
                db.execute(
                    "INSERT INTO alerts(user_id,metric,metric_id,alert_type,message,severity) "
                    "VALUES(?, 'appointment', NULL, 'reminder', ?, 'info')",
                    (appointment["user_id"], "Sắp đến lịch hẹn: " + place),
                )
                db.execute(
                    "UPDATE appointments SET reminder_sent_at=? "
                    "WHERE id=? AND reminder_sent_at IS NULL",
                    (now.isoformat(), appointment["id"]),
                )


def start_reminder_scheduler():
    global _scheduler
    if _scheduler and _scheduler.running:
        return
    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(
        dispatch_due_reminders,
        "interval",
        seconds=30,
        id="healthbot-reminders",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    _scheduler.start()


def stop_reminder_scheduler():
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
    _scheduler = None

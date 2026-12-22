# Kiến trúc, API và cơ sở dữ liệu

## Kiến trúc

```mermaid
flowchart LR
 UI[Giao diện HTML/JS: app/static] -->|HTTP + JWT| API[FastAPI: app/main.py]
 API --> R[Router: chatbot, medications, appointments]
 R --> E[symptom_engine]
 API --> DB[(SQLite)]
 R --> DB
```

## API

| Phương thức | Đường dẫn |
|---|---|
| GET | `/api/health` |
| POST | `/api/auth/register` |
| POST | `/api/auth/login` |
| GET | `/api/me` |
| PUT | `/api/account` |
| DELETE | `/api/account` |
| PUT | `/api/account/password` |
| GET | `/api/admin/users` |
| PUT | `/api/admin/users/{user_id}/role` |
| GET | `/api/profile` |
| PUT | `/api/profile` |
| DELETE | `/api/profile` |
| GET | `/api/metrics` |
| POST | `/api/metrics` |
| PUT | `/api/metrics/{mid}` |
| DELETE | `/api/metrics/{mid}` |
| POST | `/api/metrics/import-csv` |
| GET | `/api/thresholds` |
| POST | `/api/thresholds` |
| GET | `/api/alerts` |
| GET | `/api/alerts/history` |
| PATCH | `/api/alerts/{alert_id}/acknowledge` |
| GET | `/api/goals` |
| POST | `/api/goals` |
| GET | `/api/analytics/trends` |
| GET | `/api/reminders` |
| POST | `/api/reminders` |
| PUT | `/api/reminders/{rid}` |
| DELETE | `/api/reminders/{rid}` |
| GET | `/api/shares` |
| POST | `/api/shares` |
| PUT | `/api/shares/{sid}` |
| DELETE | `/api/shares/{sid}` |
| GET | `/api/shared/mine` |
| GET | `/api/shared/{owner_id}/metrics` |
| GET | `/api/shared/{owner_id}/profile` |
| GET | `/api/reports/export.xlsx` |
| GET | `/api/reports/export.pdf` |
| GET | `/` |
| GET | `/api/symptoms/catalog` |
| GET | `/api/symptoms/nlp-status` |
| POST | `/api/symptoms/start` |
| POST | `/api/symptoms/intake` |
| POST | `/api/assistant/intake` |
| POST | `/api/symptoms/message` |
| POST | `/api/assistant/start` |
| GET | `/api/assistant/sessions` |
| GET | `/api/assistant/sessions/{session_id}` |
| POST | `/api/assistant/message` |
| GET | `/api/medications` |
| POST | `/api/medications` |
| PUT | `/api/medications/{medication_id}` |
| DELETE | `/api/medications/{medication_id}` |
| GET | `/api/medications/due` |
| POST | `/api/medications/{medication_id}/logs` |
| GET | `/api/medications/{medication_id}/logs` |
| POST | `/api/medications/{medication_id}/taken` |
| GET | `/api/appointments` |
| POST | `/api/appointments` |
| GET | `/api/appointments/due` |
| PUT | `/api/appointments/{appointment_id}` |
| DELETE | `/api/appointments/{appointment_id}` |

Chi tiết tham số xem tại `/docs` khi ứng dụng đang chạy.

## Cơ sở dữ liệu

- `alerts`: id, user_id, metric, metric_id, alert_type, message, severity, created_at, acknowledged
- `appointments`: id, user_id, specialty, preferred_at, reason, note, doctor_name, location, remind_before_minutes, status, created_at
- `chat_sessions`: id, owner_id, age, sex, state_json, created_at, updated_at
- `medication_logs`: id, user_id, medication_id, taken_at, status, scheduled_for, note
- `medications`: id, user_id, name, dose, instructions, schedule_times, start_date, end_date, repeat_rule, notes, active, created_at
- `metric_goals`: id, user_id, metric, target_value, unit
- `metrics`: id, user_id, metric, value, secondary_value, unit, measured_at, note, created_at
- `profiles`: user_id, full_name, birth_date, sex, height_cm, medical_history, health_goals
- `reminders`: id, user_id, reminder_type, title, due_at, repeat_rule, active
- `shares`: id, owner_id, viewer_id, scope, consented_at, revoked_at, expires_at
- `thresholds`: id, user_id, metric, min_value, max_value, min_secondary, max_secondary, sudden_change_pct, source_name, source_url, context
- `users`: id, username, password_hash, role, created_at, active, email, token_version

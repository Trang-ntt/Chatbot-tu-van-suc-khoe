import bcrypt
from datetime import date, datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app import db
from app.main import app


def make_user(conn, username, role="user"):
    return conn.execute(
        "INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",
        (username, bcrypt.hashpw(b"Password123!", bcrypt.gensalt()).decode(), role)
    ).lastrowid


def auth(client, username):
    r = client.post("/api/auth/login", json={"username": username, "password": "Password123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_guest_symptom_analysis_works_without_login(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "guest.db"))
    db.init_db()
    with TestClient(app) as client:
        start = client.post("/api/symptoms/start", json={"age": 23, "sex": "Nữ"})
        assert start.status_code == 200, start.text
        sid = start.json()["session_id"]
        result = client.post("/api/symptoms/message", json={
            "session_id": sid, "message": "Tôi bị sốt, ho và đau họng"
        })
        assert result.status_code == 200, result.text
        assert result.json()["loai"] in {"cau_hoi", "ket_qua"}
        assert client.post("/api/assistant/start").status_code == 401


def test_personal_assistant_is_authenticated_and_user_scoped(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "assistant.db"))
    db.init_db()
    with db.connect() as conn:
        first = make_user(conn, "first")
        second = make_user(conn, "second")
        for uid in (first, second):
            conn.execute(
                "INSERT INTO profiles(user_id,birth_date,sex) VALUES(?,?,?)",
                (uid, "2000-01-01", "Nữ")
            )
        conn.execute(
            "INSERT INTO metrics(user_id,metric,value,unit,measured_at) VALUES(?,?,?,?,?)",
            (first, "weight", 49, "kg", "2026-11-20T08:00:00+00:00")
        )
        conn.execute(
            "INSERT INTO metrics(user_id,metric,value,unit,measured_at) VALUES(?,?,?,?,?)",
            (second, "weight", 91, "kg", "2026-11-20T08:00:00+00:00")
        )
    with TestClient(app) as client:
        h1, h2 = auth(client, "first"), auth(client, "second")
        sid = client.post("/api/assistant/start", headers=h1).json()["session_id"]
        own = client.post("/api/assistant/message", headers=h1, json={
            "session_id": sid, "message": "Tôi bị sốt và ho"
        })
        assert own.status_code == 200, own.text
        assert "49" in own.json()["health_context"]
        assert "91" not in own.json()["health_context"]
        cross = client.post("/api/assistant/message", headers=h2, json={
            "session_id": sid, "message": "Tôi bị đau đầu"
        })
        assert cross.status_code == 404


def test_appointment_and_medication_workflows_are_user_scoped(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "care.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "careuser")
        make_user(conn, "otheruser")
    with TestClient(app) as client:
        h1, h2 = auth(client, "careuser"), auth(client, "otheruser")
        appointment = client.post("/api/appointments", headers=h1, json={
            "specialty": "Nội tổng quát", "location": "Phòng khám A", "preferred_at": "2027-01-15T09:00:00+07:00",
            "reason": "Khám sức khỏe định kỳ"
        })
        assert appointment.status_code == 200, appointment.text
        appointment_id = appointment.json()["id"]
        assert client.get("/api/appointments", headers=h2).json() == []
        assert client.delete(f"/api/appointments/{appointment_id}", headers=h2).status_code == 404

        med = client.post("/api/medications", headers=h1, json={
            "name": "Thuốc demo", "instructions": "Theo đơn bác sĩ",
            "schedule_times": ["08:00", "20:00"], "start_date": "2026-11-25",
            "repeat_rule": "daily"
        })
        assert med.status_code == 200, med.text
        listed = client.get("/api/medications", headers=h1).json()
        assert listed[0]["name"] == "Thuốc demo"
        assert client.get("/api/medications", headers=h2).json() == []
        assert client.delete(f"/api/medications/{med.json()['id']}", headers=h2).status_code == 404


def test_assistant_requires_profile_age_and_sex(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "profile-required.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "incomplete")
    with TestClient(app) as client:
        headers = auth(client, "incomplete")
        response = client.post("/api/assistant/start", headers=headers)
        assert response.status_code == 400
        assert "Hồ sơ cá nhân" in response.json()["detail"]


def test_medication_due_uses_browser_local_time(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "med-due.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "dueuser")
    with TestClient(app) as client:
        headers = auth(client, "dueuser")
        today = date.today().isoformat()
        saved = client.post("/api/medications", headers=headers, json={
            "name": "Thuốc kiểm thử", "instructions": "Theo đơn",
            "schedule_times": ["08:00"], "start_date": today,
            "repeat_rule": "daily"
        })
        assert saved.status_code == 200, saved.text
        due = client.get("/api/medications/due?local_time=" + today + "T08:00", headers=headers)
        assert due.status_code == 200, due.text
        assert len(due.json()) == 1
        invalid = client.get("/api/medications/due?local_time=bad-time", headers=headers)
        assert invalid.status_code == 400


def test_personal_chatbot_analyzes_saved_health_metrics(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "insights.db"))
    db.init_db()
    with db.connect() as conn:
        uid = make_user(conn, "insightuser")
        conn.execute(
            "INSERT INTO profiles(user_id,birth_date,sex,health_goals) VALUES(?,?,?,?)",
            (uid, "1998-06-01", "Nam", "Theo dõi cân nặng")
        )
        for value, stamp in ((70, "2026-11-19T08:00:00+00:00"),
                             (71, "2026-11-20T08:00:00+00:00"),
                             (72, "2026-11-21T08:00:00+00:00")):
            conn.execute(
                "INSERT INTO metrics(user_id,metric,value,unit,measured_at) VALUES(?,?,?,?,?)",
                (uid, "weight", value, "kg", stamp)
            )
    with TestClient(app) as client:
        headers = auth(client, "insightuser")
        sid = client.post("/api/assistant/start", headers=headers).json()["session_id"]
        response = client.post("/api/assistant/message", headers=headers, json={
            "session_id": sid, "message": "Hãy phân tích xu hướng các chỉ số sức khỏe của tôi"
        })
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["loai"] in {"tu_van_ca_nhan", "hoi_chi_so"}
        weight = next(item for item in payload["health_insights"] if item["metric"] == "weight")
        assert weight["trend"] == "tăng"
        assert weight["record_count"] == 3


def test_emergency_interrupts_pending_followup_question(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "emergency-first.db"))
    db.init_db()
    with TestClient(app) as client:
        started = client.post("/api/symptoms/start", json={"age": 28, "sex": "Nữ"})
        sid = started.json()["session_id"]
        with db.connect() as conn:
            row = conn.execute("SELECT state_json FROM chat_sessions WHERE id=?", (sid,)).fetchone()
            state = json.loads(row["state_json"])
            state["cau_hoi_dang_cho"] = 0
            state["so_cau_hoi"] = 2
            conn.execute("UPDATE chat_sessions SET state_json=? WHERE id=?",
                         (json.dumps(state, ensure_ascii=False), sid))
        response = client.post("/api/symptoms/message", json={
            "session_id": sid, "message": "Có, tôi khó thở dữ dội"
        })
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["loai"] == "canh_bao_cap_cuu"
        assert payload["muc_canh_bao"] == "khan_cap"
        assert "không chờ chatbot" in payload["tin_nhan"]


def test_negated_red_flags_do_not_trigger_emergency():
    from app.symptom_engine import bot
    assert bot.phan_loai_canh_bao("Tôi không khó thở và không đau ngực") is None
    assert bot.phan_loai_canh_bao("Tôi không bị khó thở nặng") is None


def test_symptom_dictionary_covers_model_and_has_vietnamese_labels():
    from app.symptom_engine import bot
    assert set(bot.TCS) == set(bot.VI_TC)
    assert set(bot.BENH) == set(bot.VI_BENH)
    assert all(str(bot.VI_TC[key]).strip() and bot.VI_TC[key].casefold() != key.casefold()
               for key in bot.TCS)
    assert all(str(bot.VI_BENH[key]).strip() and bot.VI_BENH[key].casefold() != key.casefold()
               for key in bot.BENH)
    import re
    allowed_symptom_terms = set("protein vitamin insulin cocaine heroin methamphetamine hiv aids hpv covid virus bacterial viral fungal fungus parasite polyp sarcoma lichen herpes herpangina cholesteatoma achalasia tic stress folate glucocorticoid hormone hormones dopamine serotonin cholesterol creatinine bilirubin hemoglobin hematocrit".split())
    for english, vietnamese in bot.VI_TC.items():
        source_words = set(re.findall(r"[a-z]{3,}", english.casefold()))
        translated_words = set(re.findall(r"[a-z]{3,}", vietnamese.casefold()))
        assert not ((source_words & translated_words) - allowed_symptom_terms), (english, vietnamese)
    english_function_words = set("and or the of with due to after before from in on at for by as is are was were".split())
    for english, vietnamese in bot.VI_BENH.items():
        source_words = set(re.findall(r"[a-z]{2,}", english.casefold()))
        translated_words = set(re.findall(r"[a-z]{2,}", vietnamese.casefold()))
        assert not ((source_words & translated_words) & english_function_words), (english, vietnamese)


def test_semantic_nlp_only_adds_symptom_candidates(monkeypatch):
    from app.symptom_engine import bot
    symptom_index = bot.TCS.index("shortness of breath")
    monkeypatch.setattr(bot.semantic_nlp, "extract_semantic",
                        lambda text, phrases: ({symptom_index}, set()))
    present, absent = bot.trich("Tôi cảm thấy hụt hơi khi leo cầu thang")
    assert symptom_index in present
    assert symptom_index not in absent


def test_disease_explanation_uses_confirmed_symptoms():
    from app.symptom_engine import bot
    symptom_index = bot.TCS.index("shortness of breath")
    explanation = bot.giai_thich_benh(0, {symptom_index}, set())
    assert explanation["trieu_chung_phu_hop"]
    assert explanation["trieu_chung_phu_hop"][0]["ten"] == bot.ten_tc(symptom_index)
    assert "dữ liệu huấn luyện" in explanation["giai_thich"]


def test_age_and_sex_do_not_invent_disease_score_weights():
    from app.symptom_engine import bot
    symptom_index = bot.TCS.index("shortness of breath")
    adult = bot.tinh({symptom_index}, set(), 25, "nam")
    older = bot.tinh({symptom_index}, set(), 78, "nu")
    assert adult == older
    prostate = bot.thong_tin_tuoi("benign prostatic hyperplasia (bph)", 65, "nu")
    assert prostate["phu_hop_tuoi"] == "Không áp dụng theo giới tính khai báo"


def test_guest_symptom_catalog_exposes_model_vocabulary():
    with TestClient(app) as client:
        response = client.get("/api/symptoms/catalog")
        assert response.status_code == 200
        assert len(response.json()) == 377
        assert all(item["name"] for item in response.json())


def test_emergency_screening_does_not_misread_nasal_congestion():
    from app.symptom_engine import bot
    assert bot.phan_loai_canh_bao("Tôi bị sốt, ho và ngạt mũi") is None
    assert bot.phan_loai_canh_bao("Tôi không có cảm giác khó thở") is None
    assert bot.phan_loai_canh_bao("Tôi khó thở nhẹ") == "can_danh_gia_som"
    assert bot.phan_loai_canh_bao("Tôi bị méo miệng đột ngột") == "khan_cap"


def test_appointment_provider_and_browser_reminder_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "appointment-reminder.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "apptuser")
        make_user(conn, "apptother")
    with TestClient(app) as client:
        headers = auth(client, "apptuser")
        now = datetime.now(timezone.utc)
        preferred = (now + timedelta(minutes=30)).isoformat()
        created = client.post("/api/appointments", headers=headers, json={
            "specialty": "Tim mạch", "location": "Phòng khám A", "preferred_at": preferred,
            "reason": "Tái khám huyết áp", "doctor_name": "Bác sĩ thử nghiệm",
            "location": "Cơ sở mô phỏng", "remind_before_minutes": 60
        })
        assert created.status_code == 200, created.text
        listed = client.get("/api/appointments", headers=headers)
        assert listed.status_code == 200
        assert listed.json()[0]["doctor_name"] == "Bác sĩ thử nghiệm"
        assert listed.json()[0]["location"] == "Cơ sở mô phỏng"
        local_clock = now.strftime("%Y-%m-%dT%H:%M")
        due = client.get("/api/appointments/due?local_time=" + local_clock, headers=headers)
        assert due.status_code == 200, due.text
        assert len(due.json()) == 1
        other = auth(client, "apptother")
        assert client.get("/api/appointments/due?local_time=" + local_clock, headers=other).json() == []


def test_medication_intake_log_is_user_scoped(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "medication-log.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "medloguser")
        make_user(conn, "othermedlog")
    with TestClient(app) as client:
        headers = auth(client, "medloguser")
        created = client.post("/api/medications", headers=headers, json={
            "name": "Thuốc theo đơn", "instructions": "Theo hướng dẫn bác sĩ",
            "schedule_times": ["08:00"], "start_date": date.today().isoformat(),
            "repeat_rule": "daily"
        })
        assert created.status_code == 200, created.text
        medication_id = created.json()["id"]
        taken = client.post(f"/api/medications/{medication_id}/taken", headers=headers)
        assert taken.status_code == 200, taken.text
        logs = client.get(f"/api/medications/{medication_id}/logs", headers=headers)
        assert logs.status_code == 200
        assert len(logs.json()) == 1
        other = auth(client, "othermedlog")
        denied = client.get(f"/api/medications/{medication_id}/logs", headers=other)
        assert denied.status_code == 404


def test_symptom_nlp_status_endpoint_is_public_and_non_diagnostic():
    with TestClient(app) as client:
        response = client.get("/api/symptoms/nlp-status")
        assert response.status_code == 200
        payload = response.json()
        assert payload["role"] == "Trích xuất/ngữ nghĩa triệu chứng; không quyết định bệnh"
        assert "model" in payload and "enabled" in payload


def test_one_page_navigation_exposes_all_user_functions():
    from pathlib import Path
    html = (Path(__file__).resolve().parents[1] / "app" / "static" / "index.html").read_text(encoding="utf-8")
    for section in ("profile", "metrics", "trends", "personalAssistant", "guestSymptoms",
                    "appointments", "medications", "thresholds", "reminders", "alerts", "history", "shares"):
        assert section in html
    assert "scrollIntoView({behavior:'smooth'" in html
    assert "loadSymptomCatalog()" in html
    assert "health_insights" in html
    assert "trieu_chung_phu_hop" in html


def test_followup_question_selects_unasked_discriminative_symptom(monkeypatch):
    import numpy as np
    from app.symptom_engine import bot
    synthetic = np.array([
        [0.90, 0.10, 0.50, 0.40],
        [0.10, 0.90, 0.50, 0.40],
        [0.50, 0.50, 0.50, 0.40],
    ])
    monkeypatch.setattr(bot, "P", synthetic)
    ranking = [(0.5, 0), (0.3, 1), (0.2, 2)]
    first = bot.cau_hoi_tiep(ranking, set())
    assert first in {0, 1}
    second = bot.cau_hoi_tiep(ranking, {first})
    assert second in {0, 1}
    assert second != first
    explanation = bot.giai_thich_cau_hoi(ranking, first)
    assert "được chọn" in explanation and "phân biệt" in explanation


def test_semantic_similarity_extractor_handles_multiple_and_negated_symptoms(monkeypatch):
    import numpy as np
    from app.symptom_engine import semantic_nlp
    class FakeSentenceEncoder:
        def encode(self, sentences, **kwargs):
            vectors = []
            for sentence in sentences:
                value = str(sentence)
                vectors.append([1.0, 0.0] if "ho" in value else [0.0, 1.0])
            return np.asarray(vectors, dtype=float)
    monkeypatch.setenv("PHOBERT_SEMANTIC", "1")
    monkeypatch.setenv("PHOBERT_SIMILARITY_THRESHOLD", "0.78")
    monkeypatch.setenv("PHOBERT_SIMILARITY_MARGIN", "0.04")
    monkeypatch.setattr(semantic_nlp, "_load_model", lambda: FakeSentenceEncoder())
    monkeypatch.setattr(semantic_nlp, "_tokenize", lambda value: value)
    monkeypatch.setattr(semantic_nlp, "_phrase_cache_key", None)
    present, absent = semantic_nlp.extract_semantic("Tôi bị ho và sốt", [("ho", 0), ("sot", 1)])
    assert present == {0, 1}
    assert absent == set()
    present, absent = semantic_nlp.extract_semantic("Tôi không bị ho", [("ho", 0), ("sot", 1)])
    assert present == set()
    assert absent == {0}


def test_guest_chat_supports_natural_greetings_and_optional_sex(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "natural-chat.db"))
    db.init_db()
    with TestClient(app) as client:
        started = client.post("/api/symptoms/start", json={"age": 22, "sex": ""})
        assert started.status_code == 200, started.text
        sid = started.json()["session_id"]
        greeting = client.post("/api/symptoms/message", json={
            "session_id": sid, "message": "Xin chào, bạn có thể giúp gì?"
        })
        assert greeting.status_code == 200, greeting.text
        assert greeting.json()["loai"] == "tro_chuyen"
        assert "kể tự nhiên" in greeting.json()["tin_nhan"] or "Chào bạn" in greeting.json()["tin_nhan"]


def test_symptom_result_contains_safe_age_aware_advice(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "advice.db"))
    db.init_db()
    with TestClient(app) as client:
        started = client.post("/api/symptoms/start", json={"age": 70, "sex": ""})
        sid = started.json()["session_id"]
        response = client.post("/api/symptoms/message", json={
            "session_id": sid, "message": "Tôi bị sốt và ho"
        })
        assert response.status_code == 200, response.text
        payload = response.json()
        # The engine may ask a discriminating follow-up first; the final result has advice.
        for _ in range(6):
            if payload.get("loai") == "ket_qua":
                break
            if payload.get("loai") == "cau_hoi":
                payload = client.post("/api/symptoms/message", json={
                    "session_id": sid, "message": "Không"
                }).json()
            else:
                break
        assert payload.get("loai") == "ket_qua"
        assert payload["nhom_tuoi_nguoi_dung"] == "Người cao tuổi (từ 60 tuổi)"
        assert payload["tu_van"]["goi_y_cham_soc"]
        assert "65" in payload["tu_van"]["luu_y_nhom_tuoi"] or "nhóm tuổi" in payload["tu_van"]["luu_y_nhom_tuoi"]


def test_personal_chat_history_is_persisted_and_user_scoped(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "chat-history.db"))
    db.init_db()
    with db.connect() as conn:
        first = make_user(conn, "historyfirst")
        second = make_user(conn, "historysecond")
        for uid in (first, second):
            conn.execute("INSERT INTO profiles(user_id,birth_date,sex) VALUES(?,?,?)",
                         (uid, "1999-01-01", "Không muốn trả lời"))
    with TestClient(app) as client:
        h1, h2 = auth(client, "historyfirst"), auth(client, "historysecond")
        started = client.post("/api/assistant/start", headers=h1)
        assert started.status_code == 200, started.text
        sid = started.json()["session_id"]
        sent = client.post("/api/assistant/message", headers=h1, json={
            "session_id": sid, "message": "Xin chào"
        })
        assert sent.status_code == 200, sent.text
        listing = client.get("/api/assistant/sessions", headers=h1)
        assert listing.status_code == 200
        assert listing.json()[0]["session_id"] == sid
        restored = client.get(f"/api/assistant/sessions/{sid}", headers=h1)
        assert restored.status_code == 200
        assert any(item["role"] == "user" and item["content"] == "Xin chào"
                   for item in restored.json()["messages"])
        assert client.get(f"/api/assistant/sessions/{sid}", headers=h2).status_code == 404


def test_personal_chat_explains_metric_data_is_not_disease_input(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "metric-limits.db"))
    db.init_db()
    with db.connect() as conn:
        uid = make_user(conn, "metriclimits")
        conn.execute("INSERT INTO profiles(user_id,birth_date,sex) VALUES(?,?,?)",
                     (uid, "1998-01-01", "Nam"))
        conn.execute("INSERT INTO metrics(user_id,metric,value,unit,measured_at) VALUES(?,?,?,?,?)",
                     (uid, "blood_pressure", 150, "mmHg", "2026-11-30T08:00:00+00:00"))
    with TestClient(app) as client:
        headers = auth(client, "metriclimits")
        sid = client.post("/api/assistant/start", headers=headers).json()["session_id"]
        response = client.post("/api/assistant/message", headers=headers, json={
            "session_id": sid, "message": "Hãy xem huyết áp và cho biết tôi mắc bệnh gì"
        })
        assert response.status_code == 200, response.text
        payload = response.json()
        assert "không chứa" in payload["boi_canh_chi_so"]
        assert "không thể dùng riêng" in payload["tin_nhan"] or payload["health_insights"]


def test_user_can_ask_for_advice_without_answering_pending_yes_no(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "advice-followup.db"))
    db.init_db()
    with TestClient(app) as client:
        started = client.post("/api/symptoms/start", json={"age": 30})
        sid = started.json()["session_id"]
        first = client.post("/api/symptoms/message", json={
            "session_id": sid, "message": "Tôi bị sốt và ho"
        }).json()
        if first.get("loai") != "cau_hoi":
            # Keep the test independent of the exact top discriminating question.
            assert first.get("loai") in {"ket_qua", "ket_qua_tham_khao_tam_thoi"}
        advice = client.post("/api/symptoms/message", json={
            "session_id": sid, "message": "Vậy tôi nên làm gì?"
        })
        assert advice.status_code == 200, advice.text
        payload = advice.json()
        assert payload["loai"] == "tu_van"
        assert payload["tu_van"]["goi_y_cham_soc"]


def test_personal_chat_history_lasts_longer_than_guest_session(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "history-expiry.db"))
    db.init_db()
    with db.connect() as conn:
        uid = make_user(conn, "expiryuser")
        conn.execute("INSERT INTO profiles(user_id,birth_date,sex) VALUES(?,?,?)",
                     (uid, "2000-01-01", ""))
    with TestClient(app) as client:
        headers = auth(client, "expiryuser")
        personal = client.post("/api/assistant/start", headers=headers).json()["session_id"]
        guest = client.post("/api/symptoms/start", json={"age": 26}).json()["session_id"]
        old = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
        with db.connect() as conn:
            conn.execute("UPDATE chat_sessions SET created_at=? WHERE id IN (?,?)",
                         (old, personal, guest))
        assert client.get(f"/api/assistant/sessions/{personal}", headers=headers).status_code == 200
        expired = client.post("/api/symptoms/message", json={
            "session_id": guest, "message": "Tôi bị ho"
        })
        assert expired.status_code == 410


def test_yes_no_parser_accepts_natural_short_vietnamese_answers():
    from app.symptom_engine import bot
    assert bot.tra_loi_co_khong("Dạ có") is True
    assert bot.tra_loi_co_khong("Mình không") is False
    assert bot.tra_loi_co_khong("Không có") is False
    assert bot.tra_loi_co_khong("Mình có đau đầu") is None


def test_medication_crud_status_history_and_owner_scope(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "medication-crud.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "medowner")
        make_user(conn, "medother")
    with TestClient(app) as client:
        owner, other = auth(client, "medowner"), auth(client, "medother")
        payload = {"name":"Vitamin demo","dose":"1 viên/lần","instructions":"Theo đơn",
                   "schedule_times":["08:00","20:00"],"start_date":date.today().isoformat(),
                   "end_date":"","repeat_rule":"daily","notes":"Kiểm thử"}
        created = client.post("/api/medications", headers=owner, json=payload)
        assert created.status_code == 200, created.text
        mid = created.json()["id"]
        assert client.get("/api/medications", headers=owner).json()[0]["dose"] == "1 viên/lần"
        changed = {**payload,"name":"Vitamin đã sửa","dose":"2 viên/lần"}
        assert client.put(f"/api/medications/{mid}", headers=owner, json=changed).status_code == 200
        assert client.get("/api/medications", headers=owner).json()[0]["dose"] == "2 viên/lần"
        today = date.today().isoformat()
        assert client.post(f"/api/medications/{mid}/logs", headers=owner,
                           json={"status":"taken","scheduled_for":today+"T08:00"}).status_code == 200
        assert client.post(f"/api/medications/{mid}/logs", headers=owner,
                           json={"status":"not_taken","scheduled_for":today+"T20:00"}).status_code == 200
        assert client.post(f"/api/medications/{mid}/logs", headers=owner,
                           json={"status":"missed","scheduled_for":today+"T22:00"}).status_code == 200
        history = client.get(f"/api/medications/{mid}/logs", headers=owner).json()
        assert {row["status"] for row in history} == {"taken","not_taken","missed"}
        assert client.get(f"/api/medications/{mid}/logs", headers=other).status_code == 404
        assert client.put(f"/api/medications/{mid}", headers=other, json=changed).status_code == 404
        assert client.delete(f"/api/medications/{mid}", headers=other).status_code == 404
        assert client.delete(f"/api/medications/{mid}", headers=owner).status_code == 200


def test_medication_due_skips_logged_occurrence(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "medication-due-logged.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "meddue")
    with TestClient(app) as client:
        headers = auth(client, "meddue")
        today = date.today().isoformat()
        created = client.post("/api/medications", headers=headers, json={
            "name":"Thuốc giờ cố định","dose":"1 viên","schedule_times":["08:00"],
            "start_date":today,"repeat_rule":"daily"})
        mid = created.json()["id"]
        assert client.get(f"/api/medications/due?local_time={today}T08:00",headers=headers).json()
        client.post(f"/api/medications/{mid}/logs",headers=headers,
                    json={"status":"taken","scheduled_for":today+"T08:00"})
        assert client.get(f"/api/medications/due?local_time={today}T08:00",headers=headers).json()==[]


def test_json_measurement_rejects_non_finite_values(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "finite-measurements.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "finiteuser")
    with TestClient(app) as client:
        headers = auth(client, "finiteuser")
        base = {
            "metric": "weight", "value": 60, "unit": "kg",
            "measured_at": "2026-12-20T08:00:00+07:00"
        }
        primary = client.post("/api/metrics", headers={**headers,"Content-Type":"application/json"},
                              content=__import__("json").dumps({**base, "value": float("inf")}))
        assert primary.status_code == 400
        pressure = client.post("/api/metrics", headers={**headers,"Content-Type":"application/json"}, content=__import__("json").dumps({
            "metric": "blood_pressure", "value": 120,
            "secondary_value": float("inf"), "unit": "mmHg",
            "measured_at": "2026-12-20T08:00:00+07:00"
        }))
        assert pressure.status_code == 400
        assert client.get("/api/metrics", headers=headers).json() == []


def test_threshold_api_rejects_non_finite_bounds(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "finite-thresholds.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "thresholdfinite")

    with TestClient(app) as client:
        headers = auth(client, "thresholdfinite")
        base = {
            "metric": "weight",
            "min_value": 50,
            "max_value": 80,
            "sudden_change_pct": 20,
            "source_name": "Nguồn kiểm thử",
            "source_url": "https://example.org/reference",
            "context": "Dữ liệu kiểm thử, không phải khuyến nghị y tế"
        }
        for field, value in (
            ("min_value", float("nan")),
            ("max_value", float("inf")),
            ("min_value", float("-inf")),
        ):
            payload = {**base, field: value}
            response = client.post("/api/thresholds", headers={**headers,"Content-Type":"application/json"}, content=__import__("json").dumps(payload))
            assert response.status_code == 400, (field, value, response.text)

        valid = client.post("/api/thresholds", headers=headers, json=base)
        assert valid.status_code == 200, valid.text
        saved = client.get("/api/thresholds", headers=headers)
        assert saved.status_code == 200
        assert len(saved.json()) == 1
        assert saved.json()[0]["min_value"] == 50


def test_protected_endpoints_return_401_without_authorization_header(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "missing-auth.db"))
    db.init_db()
    with TestClient(app) as client:
        assert client.get("/api/me").status_code == 401
        assert client.get("/api/profile").status_code == 401


def test_auth_rejects_jwt_without_valid_user_subject(tmp_path, monkeypatch):
    import jwt
    from datetime import datetime, timedelta, timezone
    from app.deps import SECRET

    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "jwt-subject.db"))
    db.init_db()
    malformed_tokens = [
        jwt.encode({"exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
                   SECRET, algorithm="HS256"),
        jwt.encode({"sub": "not-a-user-id",
                    "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
                   SECRET, algorithm="HS256"),
    ]
    with TestClient(app) as client:
        for token in malformed_tokens:
            response = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
            assert response.status_code == 401, response.text


def test_shared_health_access_stops_when_owner_is_inactive(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "inactive-share-owner.db"))
    db.init_db()
    with db.connect() as conn:
        owner_id = make_user(conn, "inactiveowner")
        make_user(conn, "inactiveviewer", role="viewer")
        conn.execute(
            "INSERT INTO profiles(user_id,birth_date,sex) VALUES(?,?,?)",
            (owner_id, "1990-01-01", "Nữ")
        )
        conn.execute(
            "INSERT INTO metrics(user_id,metric,value,unit,measured_at) VALUES(?,?,?,?,?)",
            (owner_id, "weight", 60, "kg", "2026-12-01T08:00:00+00:00")
        )
        viewer_id = conn.execute(
            "SELECT id FROM users WHERE username=?", ("inactiveviewer",)
        ).fetchone()["id"]
        conn.execute(
            "INSERT INTO shares(owner_id,viewer_id,scope) VALUES(?,?,?)",
            (owner_id, viewer_id, "profile_and_metrics")
        )

    with TestClient(app) as client:
        viewer_headers = auth(client, "inactiveviewer")
        assert len(client.get("/api/shared/mine", headers=viewer_headers).json()) == 1

        with db.connect() as conn:
            conn.execute("UPDATE users SET active=0 WHERE username=?", ("inactiveowner",))

        assert client.get("/api/shared/mine", headers=viewer_headers).json() == []
        assert client.get(
            f"/api/shared/{owner_id}/metrics", headers=viewer_headers
        ).status_code == 403
        assert client.get(
            f"/api/shared/{owner_id}/profile", headers=viewer_headers
        ).status_code == 403


def test_demo_accounts_are_not_seeded_on_startup_by_default(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "no-demo-seed.db"))
    monkeypatch.delenv("SEED_DEMO_DATA", raising=False)
    with TestClient(app):
        with db.connect() as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM users WHERE username IN "
                "('admin_demo','user_demo','viewer_demo')"
            ).fetchone()[0]
    assert count == 0


def test_demo_accounts_are_seeded_only_when_explicitly_enabled(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "demo-seed-enabled.db"))
    monkeypatch.setenv("SEED_DEMO_DATA", "1")
    with TestClient(app):
        with db.connect() as conn:
            users = conn.execute(
                "SELECT username,role FROM users WHERE username IN "
                "('admin_demo','user_demo','viewer_demo')"
            ).fetchall()
    assert {row["username"] for row in users} == {
        "admin_demo", "user_demo", "viewer_demo"
    }
    assert next(row["role"] for row in users if row["username"] == "admin_demo") == "admin"


def test_sudden_change_alert_uses_previous_chronological_measurement(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "chronological-alerts.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "backfillnone")
        make_user(conn, "backfillprevious")

    with TestClient(app) as client:
        no_previous = auth(client, "backfillnone")
        # The only existing record is in the future relative to this import.
        future = client.post("/api/metrics", headers=no_previous, json={
            "metric": "weight", "value": 200, "unit": "kg",
            "measured_at": "2026-12-02T02:00:00+00:00"
        })
        assert future.status_code == 200, future.text
        historical = client.post("/api/metrics", headers=no_previous, json={
            "metric": "weight", "value": 105, "unit": "kg",
            "measured_at": "2026-12-02T08:00:00+07:00"
        })
        assert historical.status_code == 200, historical.text
        assert client.get("/api/alerts", headers=no_previous).json() == []

        with_previous = auth(client, "backfillprevious")
        # Insert out of order: the future record must not be used as predecessor.
        later = client.post("/api/metrics", headers=with_previous, json={
            "metric": "weight", "value": 120, "unit": "kg",
            "measured_at": "2026-12-03T08:00:00+07:00"
        })
        assert later.status_code == 200, later.text
        earlier = client.post("/api/metrics", headers=with_previous, json={
            "metric": "weight", "value": 100, "unit": "kg",
            "measured_at": "2026-12-01T23:00:00+07:00"
        })
        assert earlier.status_code == 200, earlier.text
        inserted_between = client.post("/api/metrics", headers=with_previous, json={
            "metric": "weight", "value": 125, "unit": "kg",
            "measured_at": "2026-12-02T08:00:00+07:00"
        })
        assert inserted_between.status_code == 200, inserted_between.text

        alerts = client.get("/api/alerts", headers=with_previous)
        assert alerts.status_code == 200
        assert any(item["alert_type"] == "change" for item in alerts.json())


def test_deleting_measurement_removes_its_generated_alerts(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "metric-alert-cleanup.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "alertcleanup")

    with TestClient(app) as client:
        headers = auth(client, "alertcleanup")
        threshold = client.post("/api/thresholds", headers=headers, json={
            "metric": "weight",
            "min_value": 50,
            "max_value": 80,
            "source_name": "Nguồn kiểm thử",
            "source_url": "https://example.org/reference"
        })
        assert threshold.status_code == 200, threshold.text

        recorded = client.post("/api/metrics", headers=headers, json={
            "metric": "weight",
            "value": 90,
            "unit": "kg",
            "measured_at": "2026-12-20T08:00:00+07:00",
            "note": "Dữ liệu kiểm thử"
        })
        assert recorded.status_code == 200, recorded.text
        metric_id = recorded.json()["id"]

        alerts_before = client.get("/api/alerts", headers=headers)
        assert alerts_before.status_code == 200
        assert any(item["metric_id"] == metric_id for item in alerts_before.json())

        deleted = client.delete(f"/api/metrics/{metric_id}", headers=headers)
        assert deleted.status_code == 200, deleted.text
        alerts_after = client.get("/api/alerts", headers=headers)
        assert alerts_after.status_code == 200
        assert all(item["metric_id"] != metric_id for item in alerts_after.json())


def test_alert_history_paginates_and_acknowledges_only_owner_alerts(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "alert-history.db"))
    db.init_db()
    with db.connect() as conn:
        owner = make_user(conn, "alerthistoryowner")
        other = make_user(conn, "alerthistoryother")
        ids = []
        for index in range(3):
            ids.append(conn.execute(
                "INSERT INTO alerts(user_id,metric,alert_type,message,severity) "
                "VALUES(?,?,?,?,?)",
                (owner, "weight", "threshold", f"Alert {index}", "warning")
            ).lastrowid)
        other_alert = conn.execute(
            "INSERT INTO alerts(user_id,metric,alert_type,message,severity) "
            "VALUES(?,?,?,?,?)",
            (other, "weight", "threshold", "Private alert", "warning")
        ).lastrowid

    with TestClient(app) as client:
        owner_headers = auth(client, "alerthistoryowner")
        other_headers = auth(client, "alerthistoryother")

        # Existing endpoint keeps returning a list for dashboard compatibility.
        legacy = client.get("/api/alerts", headers=owner_headers)
        assert legacy.status_code == 200
        assert isinstance(legacy.json(), list)
        assert len(legacy.json()) == 3

        page = client.get("/api/alerts/history?limit=2&offset=0", headers=owner_headers)
        assert page.status_code == 200
        assert page.json()["total"] == 3
        assert len(page.json()["items"]) == 2
        assert len({item["id"] for item in page.json()["items"]}) == 2

        assert client.patch(
            f"/api/alerts/{ids[0]}/acknowledge", headers=other_headers
        ).status_code == 404
        assert client.patch(
            f"/api/alerts/{other_alert}/acknowledge", headers=owner_headers
        ).status_code == 404
        assert client.patch(
            f"/api/alerts/{ids[0]}/acknowledge", headers=owner_headers
        ).status_code == 200

        unread = client.get(
            "/api/alerts/history?unread_only=true", headers=owner_headers
        )
        assert unread.status_code == 200
        assert unread.json()["total"] == 2
        assert all(item["acknowledged"] == 0 for item in unread.json()["items"])

        invalid = client.get("/api/alerts/history?limit=201", headers=owner_headers)
        assert invalid.status_code == 400


def test_profile_rejects_oversized_user_supplied_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "profile-input-limits.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "profilelimits")
    with TestClient(app) as client:
        headers = auth(client, "profilelimits")
        base = {
            "full_name": "Người dùng thử",
            "birth_date": "2000-01-01",
            "sex": "Không muốn trả lời",
            "height_cm": 165,
            "medical_history": "",
            "health_goals": "",
        }
        assert client.put("/api/profile", headers=headers, json=base).status_code == 200
        too_long_name = {**base, "full_name": "A" * 161}
        assert client.put("/api/profile", headers=headers, json=too_long_name).status_code == 422
        too_long_history = {**base, "medical_history": "A" * 5001}
        assert client.put("/api/profile", headers=headers, json=too_long_history).status_code == 422
        too_long_goals = {**base, "health_goals": "A" * 2001}
        assert client.put("/api/profile", headers=headers, json=too_long_goals).status_code == 422


def test_excel_export_escapes_formula_like_user_notes(tmp_path, monkeypatch):
    from io import BytesIO
    from openpyxl import load_workbook
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "excel-safe.db"))
    db.init_db()
    with db.connect() as conn:
        uid = make_user(conn, "exceluser")
        conn.execute(
            "INSERT INTO metrics(user_id,metric,value,unit,measured_at,note) VALUES(?,?,?,?,?,?)",
            (uid, "weight", 60, "kg", "2026-12-20T08:00:00+07:00", "=1+1")
        )
    with TestClient(app) as client:
        headers = auth(client, "exceluser")
        response = client.get("/api/reports/export.xlsx", headers=headers)
        assert response.status_code == 200, response.text
        workbook = load_workbook(BytesIO(response.content), data_only=False)
        cell = workbook["Health metrics"]["F2"]
        assert cell.value == "'=1+1"
        assert cell.data_type == "s"


def test_auth_rejects_expired_and_wrong_signature_tokens(tmp_path, monkeypatch):
    import jwt
    from app import deps
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "jwt-invalid.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "jwtinvalid")
    expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        deps.SECRET, algorithm="HS256"
    )
    wrong_signature = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(minutes=10)},
        "different-signing-secret-that-is-long-enough", algorithm="HS256"
    )
    with TestClient(app) as client:
        for token in (expired, wrong_signature):
            response = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
            assert response.status_code == 401


def test_deactivated_account_rejects_previously_issued_token(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "jwt-deactivated.db"))
    db.init_db()
    with db.connect() as conn:
        uid = make_user(conn, "deactivated")
    with TestClient(app) as client:
        headers = auth(client, "deactivated")
        assert client.get("/api/me", headers=headers).status_code == 200
        with db.connect() as conn:
            conn.execute("UPDATE users SET active=0 WHERE id=?", (uid,))
        response = client.get("/api/me", headers=headers)
        assert response.status_code == 401


def test_role_change_takes_effect_for_existing_access_token(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "jwt-role-change.db"))
    db.init_db()
    with db.connect() as conn:
        uid = make_user(conn, "rolechange")
        conn.execute("INSERT INTO profiles(user_id,birth_date,sex) VALUES(?,?,?)",
                     (uid, "2000-01-01", "Không muốn trả lời"))
    with TestClient(app) as client:
        headers = auth(client, "rolechange")
        assert client.get("/api/profile", headers=headers).status_code == 200
        with db.connect() as conn:
            conn.execute("UPDATE users SET role='viewer' WHERE id=?", (uid,))
        me = client.get("/api/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["role"] == "viewer"
        assert client.get("/api/profile", headers=headers).status_code == 403


def test_health_report_exports_are_account_scoped_and_user_only(tmp_path, monkeypatch):
    from io import BytesIO
    from openpyxl import load_workbook

    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "export-scope.db"))
    db.init_db()
    with db.connect() as conn:
        owner_id = make_user(conn, "exportowner")
        other_id = make_user(conn, "exportother")
        viewer_id = make_user(conn, "exportviewer", role="viewer")
        conn.execute(
            "INSERT INTO metrics(user_id,metric,value,unit,measured_at,note) VALUES(?,?,?,?,?,?)",
            (owner_id, "weight", 61, "kg", "2026-12-01T08:00:00+00:00", "OWNER-ONLY-RECORD")
        )
        conn.execute(
            "INSERT INTO metrics(user_id,metric,value,unit,measured_at,note) VALUES(?,?,?,?,?,?)",
            (other_id, "weight", 74, "kg", "2026-12-02T08:00:00+00:00", "OTHER-ONLY-RECORD")
        )

    with TestClient(app) as client:
        owner_headers = auth(client, "exportowner")
        other_headers = auth(client, "exportother")
        viewer_headers = auth(client, "exportviewer")

        owner_response = client.get("/api/reports/export.xlsx", headers=owner_headers)
        other_response = client.get("/api/reports/export.xlsx", headers=other_headers)
        assert owner_response.status_code == 200
        assert other_response.status_code == 200

        owner_sheet = load_workbook(BytesIO(owner_response.content), read_only=True)["Health metrics"]
        other_sheet = load_workbook(BytesIO(other_response.content), read_only=True)["Health metrics"]
        owner_rows = list(owner_sheet.values)
        other_rows = list(other_sheet.values)
        owner_text = repr(owner_rows)
        other_text = repr(other_rows)
        assert "OWNER-ONLY-RECORD" in owner_text
        assert "OTHER-ONLY-RECORD" not in owner_text
        assert "OTHER-ONLY-RECORD" in other_text
        assert "OWNER-ONLY-RECORD" not in other_text

        assert client.get("/api/reports/export.xlsx", headers=viewer_headers).status_code == 403
        assert client.get("/api/reports/export.pdf", headers=viewer_headers).status_code == 403


def test_reminders_are_owner_scoped_and_validate_schedule(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "reminder-owner.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "reminderowner")
        make_user(conn, "reminderother")

    with TestClient(app) as client:
        owner = auth(client, "reminderowner")
        other = auth(client, "reminderother")
        created = client.post("/api/reminders", headers=owner, json={
            "reminder_type": "measure",
            "title": "Theo dõi chỉ số",
            "due_at": "2027-01-10T08:00:00+07:00",
            "repeat_rule": "weekly"
        })
        assert created.status_code == 200, created.text
        reminder_id = created.json()["id"]

        own_list = client.get("/api/reminders", headers=owner)
        assert own_list.status_code == 200
        assert [item["id"] for item in own_list.json()] == [reminder_id]
        assert client.get("/api/reminders", headers=other).json() == []

        # A different account cannot deactivate the owner's reminder.
        assert client.delete(
            f"/api/reminders/{reminder_id}", headers=other
        ).status_code == 404
        assert client.get("/api/reminders", headers=owner).json()[0]["active"] == 1

        assert client.delete(
            f"/api/reminders/{reminder_id}", headers=owner
        ).status_code == 200
        assert client.get("/api/reminders", headers=owner).json() == []

        invalid_type = client.post("/api/reminders", headers=owner, json={
            "reminder_type": "unknown",
            "title": "Invalid type",
            "due_at": "2027-01-10T08:00:00+07:00",
            "repeat_rule": "none"
        })
        assert invalid_type.status_code == 400

        invalid_repeat = client.post("/api/reminders", headers=owner, json={
            "reminder_type": "measure",
            "title": "Invalid repeat",
            "due_at": "2027-01-10T08:00:00+07:00",
            "repeat_rule": "monthly"
        })
        assert invalid_repeat.status_code == 400

        invalid_date = client.post("/api/reminders", headers=owner, json={
            "reminder_type": "measure",
            "title": "Invalid date",
            "due_at": "not-a-date",
            "repeat_rule": "none"
        })
        assert invalid_date.status_code == 400


def test_share_revocation_blocks_viewer_until_owner_reconsents(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "share-revocation.db"))
    db.init_db()
    with db.connect() as conn:
        owner_id = make_user(conn, "shareowner")
        viewer_id = make_user(conn, "shareviewer", role="viewer")
        conn.execute(
            "INSERT INTO metrics(user_id,metric,value,unit,measured_at) VALUES(?,?,?,?,?)",
            (owner_id, "weight", 64, "kg", "2026-12-01T08:00:00+00:00")
        )
        share_id = conn.execute(
            "INSERT INTO shares(owner_id,viewer_id,scope) VALUES(?,?,?)",
            (owner_id, viewer_id, "metrics")
        ).lastrowid

    with TestClient(app) as client:
        owner_headers = auth(client, "shareowner")
        viewer_headers = auth(client, "shareviewer")
        endpoint = f"/api/shared/{owner_id}/metrics"

        assert client.get(endpoint, headers=viewer_headers).status_code == 200
        assert len(client.get("/api/shared/mine", headers=viewer_headers).json()) == 1

        revoked = client.delete(f"/api/shares/{share_id}", headers=owner_headers)
        assert revoked.status_code == 200, revoked.text
        assert client.get(endpoint, headers=viewer_headers).status_code == 403
        assert client.get("/api/shared/mine", headers=viewer_headers).json() == []

        denied_reconsent = client.post("/api/shares", headers=owner_headers, json={
            "viewer_username": "shareviewer", "scope": "metrics", "consent": False
        })
        assert denied_reconsent.status_code == 400
        assert client.get(endpoint, headers=viewer_headers).status_code == 403

        renewed = client.post("/api/shares", headers=owner_headers, json={
            "viewer_username": "shareviewer", "scope": "metrics", "consent": True
        })
        assert renewed.status_code == 200, renewed.text
        assert client.get(endpoint, headers=viewer_headers).status_code == 200
        assert len(client.get("/api/shared/mine", headers=viewer_headers).json()) == 1

        assert client.delete(f"/api/shares/{share_id}", headers=viewer_headers).status_code == 403


def test_share_scope_separates_profile_from_metrics(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "share-scope.db"))
    db.init_db()
    with db.connect() as conn:
        owner_id = make_user(conn, "scopeowner")
        viewer_id = make_user(conn, "scopeviewer", role="viewer")
        conn.execute(
            "INSERT INTO profiles(user_id,birth_date,sex,health_goals) VALUES(?,?,?,?)",
            (owner_id, "2000-01-01", "Không muốn trả lời", "Theo dõi sức khỏe")
        )
        conn.execute(
            "INSERT INTO metrics(user_id,metric,value,unit,measured_at) VALUES(?,?,?,?,?)",
            (owner_id, "weight", 62, "kg", "2026-12-01T08:00:00+00:00")
        )
    with TestClient(app) as client:
        owner_headers = auth(client, "scopeowner")
        viewer_headers = auth(client, "scopeviewer")
        profile_url = f"/api/shared/{owner_id}/profile"
        metrics_url = f"/api/shared/{owner_id}/metrics"

        metrics_grant = client.post("/api/shares", headers=owner_headers, json={
            "viewer_username": "scopeviewer", "scope": "metrics", "consent": True
        })
        assert metrics_grant.status_code == 200, metrics_grant.text
        assert client.get(metrics_url, headers=viewer_headers).status_code == 200
        assert client.get(profile_url, headers=viewer_headers).status_code == 403

        profile_grant = client.post("/api/shares", headers=owner_headers, json={
            "viewer_username": "scopeviewer", "scope": "profile_and_metrics", "consent": True
        })
        assert profile_grant.status_code == 200, profile_grant.text
        profile = client.get(profile_url, headers=viewer_headers)
        assert profile.status_code == 200, profile.text
        assert profile.json()["health_goals"] == "Theo dõi sức khỏe"

        # Revoking the broader grant must leave the independent metrics grant active.
        grants = client.get("/api/shares", headers=owner_headers).json()
        broad = next(row for row in grants if row["scope"] == "profile_and_metrics")
        assert client.delete(f"/api/shares/{broad['id']}", headers=owner_headers).status_code == 200
        assert client.get(profile_url, headers=viewer_headers).status_code == 403
        assert client.get(metrics_url, headers=viewer_headers).status_code == 200


def test_csv_import_skips_non_finite_measurements(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "csv-finite.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "csv_finite_user")

    csv_content = (
        "metric,value,secondary_value,unit,measured_at,note\n"
        "weight,NaN,,kg,2026-12-23T08:00:00,not finite\n"
        "weight,Infinity,,kg,2026-12-23T08:01:00,infinite\n"
        "blood_pressure,120,Infinity,mmHg,2026-12-23T08:02:00,infinite secondary\n"
        "weight,60,,kg,2026-12-23T08:03:00,valid\n"
    )
    with TestClient(app) as client:
        headers = auth(client, "csv_finite_user")
        response = client.post(
            "/api/metrics/import-csv",
            headers=headers,
            files={"file": ("measurements.csv", csv_content.encode(), "text/csv")}
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"inserted": 1, "skipped": 3}
        with db.connect() as conn:
            rows = conn.execute(
                "SELECT value,secondary_value FROM metrics WHERE user_id=(SELECT id FROM users WHERE username=?)",
                ("csv_finite_user",)
            ).fetchall()
        assert len(rows) == 1
        assert rows[0]["value"] == 60
        assert rows[0]["secondary_value"] is None


def test_production_jwt_secret_rejects_demo_and_placeholder_values():
    import pytest
    from app.deps import validate_jwt_secret
    with pytest.raises(RuntimeError, match="unique JWT_SECRET"):
        validate_jwt_secret("local-development-secret-not-for-deployment", "production")
    with pytest.raises(RuntimeError, match="unique JWT_SECRET"):
        validate_jwt_secret("replace-with-a-random-secret-at-least-32-characters", "prod")


def test_production_jwt_secret_accepts_unique_long_value():
    from app.deps import validate_jwt_secret
    secret = "a-unique-production-secret-with-more-than-32-characters"
    assert validate_jwt_secret(secret, "production") == secret


def test_profile_birth_date_requires_exact_iso_calendar_date(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "profile-birth-date.db"))
    db.init_db()
    with db.connect() as conn:
        make_user(conn, "profilebirth")
    with TestClient(app) as client:
        headers = auth(client, "profilebirth")
        base = {"full_name": "Test User", "birth_date": "2000-01-01", "sex": "", "height_cm": None, "medical_history": "", "health_goals": ""}
        assert client.put("/api/profile", headers=headers, json=base).status_code == 200
        for invalid in ("20000101", "2000-1-01", "2026-W52-3", "2026-02-30", "2099-01-01"):
            response = client.put("/api/profile", headers=headers, json={**base, "birth_date": invalid})
            assert response.status_code == 400, (invalid, response.text)
        assert client.put("/api/profile", headers=headers, json={**base, "birth_date": ""}).status_code == 200

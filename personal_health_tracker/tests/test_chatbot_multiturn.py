from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.features import chatbot
from app.symptom_engine import bot


def _symptom_index(label):
    assert label in bot.TCS
    return bot.TCS.index(label)


def test_guest_session_accumulates_symptoms_across_messages(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "chat-multiturn.db"))
    monkeypatch.setattr(bot.semantic_nlp, "extract_semantic", lambda *_args: (set(), set()))
    # Avoid adaptive follow-up questions so this test isolates state accumulation.
    monkeypatch.setattr(bot, "cau_hoi_tiep", lambda *_args: None)
    db.init_db()

    with TestClient(app) as client:
        started = client.post(
            "/api/symptoms/start", json={"age": 24, "sex": "Nữ"}
        )
        assert started.status_code == 200, started.text
        sid = started.json()["session_id"]

        first = client.post(
            "/api/symptoms/message",
            json={"session_id": sid, "message": "Tôi bị sốt và ho"},
        )
        assert first.status_code == 200, first.text

        second = client.post(
            "/api/symptoms/message",
            json={"session_id": sid, "message": "Ngoài ra tôi còn đau đầu"},
        )
        assert second.status_code == 200, second.text

        state = chatbot._load_session(sid, None)
        confirmed = set(state["co"])
        assert _symptom_index("fever") in confirmed
        assert _symptom_index("cough") in confirmed
        assert _symptom_index("headache") in confirmed
        assert len(state["messages"]) == 4
        assert state["messages"][0]["content"] == "Tôi bị sốt và ho"
        assert state["messages"][2]["content"] == "Ngoài ra tôi còn đau đầu"


def test_user_correction_moves_symptom_from_present_to_absent(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "chat-correction.db"))
    monkeypatch.setattr(bot.semantic_nlp, "extract_semantic", lambda *_args: (set(), set()))
    monkeypatch.setattr(bot, "cau_hoi_tiep", lambda *_args: None)
    db.init_db()

    with TestClient(app) as client:
        started = client.post(
            "/api/symptoms/start", json={"age": 24, "sex": "Nữ"}
        )
        sid = started.json()["session_id"]
        first = client.post(
            "/api/symptoms/message",
            json={"session_id": sid, "message": "Tôi bị sốt"},
        )
        assert first.status_code == 200, first.text

        correction = client.post(
            "/api/symptoms/message",
            json={"session_id": sid, "message": "Tôi không bị sốt"},
        )
        assert correction.status_code == 200, correction.text

        state = integrated._load_session(sid, None)
        fever = _symptom_index("fever")
        assert fever not in set(state["co"])
        assert fever in set(state["khong"])

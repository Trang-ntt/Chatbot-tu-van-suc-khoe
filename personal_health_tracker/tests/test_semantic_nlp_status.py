from app.symptom_engine import semantic_nlp


def test_status_reports_disabled_without_loading_model(monkeypatch):
    monkeypatch.setenv("PHOBERT_SEMANTIC", "0")
    monkeypatch.setattr(semantic_nlp, "_model", None)
    monkeypatch.setattr(semantic_nlp, "_attempted", False)
    status = semantic_nlp.semantic_status()
    assert status["enabled"] is False
    assert status["loaded"] is False
    assert status["state"] == "disabled"
    assert "từ điển" in status["fallback_reason"]


def test_status_reports_lazy_model_initialization(monkeypatch):
    monkeypatch.setenv("PHOBERT_SEMANTIC", "1")
    monkeypatch.setattr(semantic_nlp, "_model", None)
    monkeypatch.setattr(semantic_nlp, "_attempted", False)
    monkeypatch.setattr(semantic_nlp, "_load_error", None)
    status = semantic_nlp.semantic_status()
    assert status["enabled"] is True
    assert status["loaded"] is False
    assert status["state"] == "not_initialized"
    assert "chưa được khởi tạo" in status["fallback_reason"]


def test_status_reports_loaded_model(monkeypatch):
    monkeypatch.setenv("PHOBERT_SEMANTIC", "1")
    model = object()
    monkeypatch.setattr(semantic_nlp, "_model", model)
    monkeypatch.setattr(semantic_nlp, "_attempted", True)
    status = semantic_nlp.semantic_status()
    assert status["enabled"] is True
    assert status["loaded"] is True
    assert status["state"] == "loaded"
    assert status["fallback_reason"] is None


def test_status_reports_failed_optional_dependency(monkeypatch):
    monkeypatch.setenv("PHOBERT_SEMANTIC", "1")
    monkeypatch.setattr(semantic_nlp, "_model", None)
    monkeypatch.setattr(semantic_nlp, "_attempted", True)
    monkeypatch.setattr(
        semantic_nlp, "_load_error", "ModuleNotFoundError: sentence_transformers"
    )
    status = semantic_nlp.semantic_status()
    assert status["enabled"] is True
    assert status["loaded"] is False
    assert status["state"] == "unavailable"
    assert "requirements-phobert.txt" in status["fallback_reason"]

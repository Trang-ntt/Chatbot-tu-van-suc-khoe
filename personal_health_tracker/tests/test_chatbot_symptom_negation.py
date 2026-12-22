import pytest

from app.symptom_engine import bot


@pytest.fixture(autouse=True)
def disable_optional_semantic_model(monkeypatch):
    # These tests target deterministic dictionary/rule extraction only.
    monkeypatch.setattr(bot.semantic_nlp, "extract_semantic", lambda *_args: (set(), set()))


def _index(english_label):
    assert english_label in bot.TCS, f"Missing symptom label in dataset: {english_label}"
    return bot.TCS.index(english_label)


def test_negation_applies_to_conjoined_symptoms():
    result = bot.trich_chi_tiet("Tôi không ho và không sốt.")

    assert _index("cough") in result["khong"]
    assert _index("fever") in result["khong"]
    assert _index("cough") not in result["co"]
    assert _index("fever") not in result["co"]


def test_contrast_word_resets_negation_scope():
    result = bot.trich_chi_tiet("Tôi không ho, nhưng bị sốt và đau đầu.")

    assert _index("cough") in result["khong"]
    assert _index("fever") in result["co"]
    assert _index("headache") in result["co"]
    assert _index("fever") not in result["khong"]
    assert _index("headache") not in result["khong"]


def test_negation_is_not_carried_across_sentence_boundary():
    result = bot.trich_chi_tiet("Tôi không ho. Tôi bị sốt.")

    assert _index("cough") in result["khong"]
    assert _index("fever") in result["co"]


def test_explicitly_negated_symptom_does_not_cancel_other_symptom():
    result = bot.trich_chi_tiet("Không đau đầu nhưng chóng mặt.")

    assert _index("headache") in result["khong"]
    assert _index("dizziness") in result["co"]
    assert _index("dizziness") not in result["khong"]

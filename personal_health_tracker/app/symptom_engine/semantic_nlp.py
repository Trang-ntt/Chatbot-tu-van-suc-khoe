"""Optional Vietnamese semantic symptom extraction using PhoBERT-SimCSE.

This module maps free-text segments to symptom vocabulary only. It never predicts
or ranks diseases; the existing Naive Bayes engine remains responsible for that.
"""
import os
import re
import logging
import numpy as np

LOGGER = logging.getLogger(__name__)
DEFAULT_MODEL = "VoVanPhuc/sup-SimCSE-VietNamese-phobert-base"
_model = None
_tokenize = None
_attempted = False
_load_error = None
_phrase_cache_key = None
_phrase_vectors = None
_phrase_indices = None


def _enabled():
    return os.getenv("PHOBERT_SEMANTIC", "1").strip().lower() not in {"0", "false", "no", "off"}


def _load_model():
    global _model, _tokenize, _attempted, _load_error
    if _attempted:
        return _model
    _attempted = True
    if not _enabled():
        _load_error = "Tính năng ngữ nghĩa đang tắt bằng PHOBERT_SEMANTIC."
        return None
    model_name = os.getenv("PHOBERT_MODEL", DEFAULT_MODEL)
    try:
        from sentence_transformers import SentenceTransformer
        try:
            from pyvi.ViTokenizer import tokenize
            _tokenize = tokenize
        except Exception:
            _tokenize = lambda value: value
        _model = SentenceTransformer(model_name, device=os.getenv("PHOBERT_DEVICE", "cpu"))
        _load_error = None
    except Exception as exc:
        _load_error = f"Không tải được mô hình ngữ nghĩa: {type(exc).__name__}: {exc}"
        LOGGER.warning("%s; tiếp tục bằng từ điển và cụm từ.", _load_error)
        _model = None
    return _model


def semantic_status():
    """Report runtime readiness without forcing a heavyweight model download."""
    enabled = _enabled()
    if not enabled:
        state = "disabled"
        fallback = "Tính năng PhoBERT đang tắt bằng PHOBERT_SEMANTIC; ứng dụng dùng từ điển."
    elif _model is not None:
        state = "loaded"
        fallback = None
    elif _attempted:
        state = "unavailable"
        if _load_error and "ModuleNotFoundError" in _load_error:
            fallback = (
                "Chưa cài thư viện NLP tùy chọn; ứng dụng đang dùng từ điển. "
                "Cài requirements-phobert.txt để bật PhoBERT-SimCSE."
            )
        else:
            fallback = (
                "Không tải được trọng số PhoBERT-SimCSE; ứng dụng đang dùng từ điển dự phòng. "
                "Kiểm tra kết nối và dung lượng bộ nhớ."
            )
    else:
        state = "not_initialized"
        fallback = (
            "Mô hình chưa được khởi tạo. Lần trích xuất ngữ nghĩa đầu tiên sẽ thử tải mô hình; "
            "nếu không khả dụng, hệ thống tiếp tục dùng từ điển."
        )
    return {
        "enabled": enabled,
        "loaded": _model is not None,
        "state": state,
        "model": os.getenv("PHOBERT_MODEL", DEFAULT_MODEL),
        "fallback_reason": fallback,
        "role": "Trích xuất/ngữ nghĩa triệu chứng; không quyết định bệnh",
    }

def _normal(value):
    import unicodedata
    value = unicodedata.normalize("NFD", str(value).lower())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn").replace("đ", "d")
    return re.sub(r"\s+", " ", value).strip()


def _segments(text):
    parts = re.split(r"[,;.!?。！？]+|\b(?:va|kem theo|kem|dong thoi|ngoai ra|cung voi)\b", _normal(text))
    cleaned = []
    for part in parts:
        part = re.sub(r"\b(?:toi|em|minh|chau|anh|chi|co|bi|dang|cam thay|hien tai)\b", " ", part)
        part = re.sub(r"\s+", " ", part).strip()
        if len(part) >= 2:
            cleaned.append(part)
    return cleaned


def _is_negated(segment):
    return bool(re.search(r"\b(?:khong|ko|chua|khong bi|khong co|khong thay)\b", segment))


def _get_phrase_vectors(model, phrase_rows):
    global _phrase_cache_key, _phrase_vectors, _phrase_indices
    pairs = sorted(set((str(phrase), int(index)) for phrase, index in phrase_rows if phrase))
    key = tuple(pairs)
    if key != _phrase_cache_key:
        phrases = [_tokenize(phrase) for phrase, _ in pairs]
        _phrase_vectors = model.encode(phrases, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        _phrase_indices = np.asarray([index for _, index in pairs], dtype=np.int32)
        _phrase_cache_key = key
    return _phrase_vectors, _phrase_indices


def extract_semantic(text, phrase_rows):
    """Return (present_indices, absent_indices) inferred from semantic similarity."""
    if not _enabled():
        return set(), set()
    model = _load_model()
    if model is None:
        return set(), set()
    segments = _segments(text)
    if not segments:
        return set(), set()
    try:
        vectors, indices = _get_phrase_vectors(model, phrase_rows)
        segment_vectors = model.encode(
            [_tokenize(segment) for segment in segments],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False
        )
        similarities = np.asarray(segment_vectors) @ np.asarray(vectors).T
        present, absent = set(), set()
        threshold = float(os.getenv("PHOBERT_SIMILARITY_THRESHOLD", "0.78"))
        margin = float(os.getenv("PHOBERT_SIMILARITY_MARGIN", "0.04"))
        for row, segment in zip(similarities, segments):
            by_symptom = {}
            for phrase_position, score in enumerate(row):
                symptom_index = int(indices[phrase_position])
                by_symptom[symptom_index] = max(by_symptom.get(symptom_index, -1.0), float(score))
            ranked = sorted(by_symptom.items(), key=lambda item: item[1], reverse=True)
            if not ranked:
                continue
            best_index, best_score = ranked[0]
            second_score = ranked[1][1] if len(ranked) > 1 else -1.0
            if best_score >= threshold and (best_score - second_score >= margin or best_score >= threshold + 0.10):
                (absent if _is_negated(segment) else present).add(best_index)
        return present, absent
    except Exception as exc:
        LOGGER.warning("PhoBERT semantic extraction failed: %s", exc)
        return set(), set()

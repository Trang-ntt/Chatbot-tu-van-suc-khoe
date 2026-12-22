"""Kiểm thử engine chatbot: dịch thuật, nhận diện triệu chứng, xếp hạng, câu hỏi, khẩn cấp, tiếp nhận, API."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.symptom_engine import bot

DATA = json.loads((Path(__file__).parent / "data" / "ca_kiem_thu_chatbot.json").read_text(encoding="utf-8"))
EN_RESIDUE = (" or ", " in ", " of ", " the ", " with ", " and ", " pain of")


# ---------- Dịch thuật ----------
def test_translation_complete_and_no_english_residue():
    assert len(bot.BENH) == 773 and len(bot.TCS) == 377
    for en, vi in {**bot.VI_BENH, **bot.VI_TC}.items():
        assert vi.strip() and vi.lower() != en.lower() or en.lower() in {"flu", "gout", "acne", "sepsis", "pregnancy"} or vi, en
        low = " " + vi.lower() + " "
        assert not any(r in low for r in EN_RESIDUE), (en, vi)


def test_reviewed_translation_fixes_are_applied():
    assert bot.VI_TC["knee swelling"] == "sưng đầu gối"
    assert bot.VI_TC["bleeding in mouth"] == "chảy máu trong miệng"
    assert bot.VI_BENH["heat stroke"].startswith("Say nóng")
    assert "thuốc lá hoặc thuốc lá" not in bot.VI_BENH["smoking or tobacco addiction"]


# ---------- Nhận diện triệu chứng ----------
def names(idx):
    return {bot.TCS[i] for i in idx}


@pytest.mark.parametrize("nhom", ["trich_xuat", "mu_trich_xuat"])
def test_extraction_regression_set(nhom):
    tp = fp = fn = 0
    for c in DATA[nhom]:
        r = bot.trich_chi_tiet(c["cau"])
        co, exp = names(r["co"]), set(c["co"])
        tp += len(co & exp); fp += len(co - exp); fn += len(exp - co)
        assert set(c["khong"]) <= names(r["khong"]), c["cau"]
    p, r_ = tp / (tp + fp), tp / (tp + fn)
    assert 2 * p * r_ / (p + r_) >= 0.93, (nhom, p, r_)


def test_equivalent_phrases_map_to_fever():
    for s in ("sốt", "nóng người", "người nóng ran", "phát sốt", "toi bi sot"):
        assert "fever" in names(bot.trich_chi_tiet(s)["co"]), s


def test_multiple_symptoms_in_one_sentence_and_ho_vs_ho():
    assert {"fever", "cough", "sore throat"} <= names(bot.trich_chi_tiet("Tôi sốt, ho và đau họng")["co"])
    assert "cough" not in names(bot.trich_chi_tiet("Họ bảo tôi nên nghỉ ngơi")["co"])
    assert names(bot.trich_chi_tiet("đau hông bên trái")["co"]) == {"hip pain"}
    assert "hip pain" not in names(bot.trich_chi_tiet("đau họng")["co"])


def test_negation_scope_does_not_swallow_following_symptoms():
    r = bot.trich_chi_tiet("không sốt nhưng ho nhiều và nghẹt mũi")
    assert "fever" in names(r["khong"]) and {"cough", "nasal congestion"} <= names(r["co"])
    r = bot.trich_chi_tiet("tôi không ho hay đau họng, chỉ bị sốt")
    assert {"cough", "sore throat"} <= names(r["khong"]) and "fever" in names(r["co"])


def test_ambiguous_group_requires_clarification():
    r = bot.trich_chi_tiet("Tôi bị đau bụng")
    assert r["mo_ho"] and r["mo_ho"][0][0] == "abdominal" and not r["co"]


def test_intake_extraction():
    ti = bot.trich_thong_tin("Tôi bị sốt 3 ngày, khá nặng, đang bị tiểu đường và cao huyết áp")
    assert ti["thoi_gian"] == "3 ngày" and ti["muc_do"] == "nang"
    assert {"Đái tháo đường", "Tăng huyết áp"} <= set(ti["benh_nen"])
    assert bot.trich_thong_tin("Tôi không bị tiểu đường").get("benh_nen") is None
    assert bot.trich_thong_tin("khởi phát đột ngột từ sáng nay")["khoi_phat"] == "đột ngột"


# ---------- Xếp hạng ----------
def test_ranking_thresholds_on_labelled_cases():
    t3 = t5 = 0
    for c in DATA["xep_hang"]:
        r = bot.trich_chi_tiet(c["cau"])
        top = [bot.BENH[j] for _, j in bot.xep_hang(r["co"], r["khong"], c["tuoi"], c["gioi"])]
        ok = set(c["chap_nhan"])
        t3 += bool(ok & set(top[:3])); t5 += bool(ok & set(top[:5]))
    n = len(DATA["xep_hang"])
    assert t3 / n >= 0.60 and t5 / n >= 0.72, (t3 / n, t5 / n)


def test_smoothing_beats_original_on_atypical_symptom():
    """Một triệu chứng bất thường không được loại bệnh: bản làm mượt phải hơn bản gốc trên ca nhiễu."""
    import numpy as np
    rng = np.random.default_rng(3)
    hit = {"goc": 0, "ben_vung": 0}
    z = np.zeros(len(bot.BENH))
    for d in range(0, 773, 4):
        x = np.flatnonzero(rng.random(bot.P.shape[1]) < bot.P[d])
        if len(x) < 3:
            continue
        ch = [int(i) for i in rng.choice(x, size=min(4, len(x)), replace=False)]
        ch[-1] = int(rng.integers(0, bot.P.shape[1]))
        for cd in hit:
            hit[cd] += d in [j for _, j in bot.tinh(set(ch), set(), che_do=cd, tien_nghiem=z)][:5]
    assert hit["ben_vung"] > hit["goc"]


def test_sex_filter_removes_clearly_inapplicable_diseases():
    co = {bot.TCS.index("pelvic pain"), bot.TCS.index("nausea")}
    top = {bot.BENH[j] for _, j in bot.xep_hang(co, set(), 30, "nam")}
    assert not top & {bot.BENH[i] for i in bot.BENH_NU}


# ---------- Câu hỏi thông minh ----------
def test_questions_discriminate_and_are_not_vague_or_repeated():
    co = {bot.TCS.index(x) for x in ("fever", "cough")}
    asked, khong = set(co), set()
    for _ in range(5):
        kq = bot.xep_hang(co, khong, 30, "nu")
        q = bot.cau_hoi_tiep(kq, asked, bot.TCS.index("fever"), "nu", 30)
        if q is None:
            break
        assert q not in asked and q not in bot.TC_MO_HO and q not in bot.TC_NAM
        ig = bot.do_loi_thong_tin(kq)
        assert ig[q] > 0.005
        asked.add(q); khong.add(q)


def test_unsure_answer_is_recognised():
    assert bot.tra_loi_khong_chac("Không chắc") and bot.tra_loi_khong_chac("mình không rõ ạ")
    assert bot.tra_loi_co_khong("Không chắc") is None


# ---------- Khẩn cấp ----------
@pytest.mark.parametrize("nhom,muc", [("canh_bao", None), ("mu_canh_bao", None)])
def test_urgency_sets(nhom, muc):
    for c in DATA[nhom]:
        assert bot.phan_loai_canh_bao(c["cau"]) == c["muc"], c["cau"]


def test_three_level_assessment():
    kq = bot.danh_gia_muc_do(None, 30, {}, {bot.TCS.index("cough")}, [])
    assert kq["muc"] == "theo_doi"
    kq = bot.danh_gia_muc_do(None, 30, {"muc_do": "nang"}, {bot.TCS.index("cough")}, [])
    assert kq["muc"] == "can_danh_gia_som" and kq["ly_do"]
    kq = bot.danh_gia_muc_do(bot.phan_loai_canh_bao_chi_tiet("tôi muốn tự tử"), 30, {}, set(), [])
    assert kq["muc"] == "khan_cap"
    kq = bot.danh_gia_muc_do(None, 2, {}, {bot.TCS.index("fever")}, [])
    assert kq["muc"] == "can_danh_gia_som"


def test_slow_walking_is_not_suicide_keyword():
    assert bot.phan_loai_canh_bao("tôi đi từ từ thôi") is None


# ---------- API ----------
def _client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "bot.db"))
    db.init_db()
    return TestClient(app)


def test_api_intake_clarification_unsure_and_result(tmp_path, monkeypatch):
    with _client(tmp_path, monkeypatch) as c:
        sid = c.post("/api/symptoms/start", json={"age": 40, "sex": "nu", "duration": "4 ngày",
                                                  "severity": "vua", "conditions": ["tiểu đường"]}).json()["session_id"]
        q = c.post("/api/symptoms/message", json={"session_id": sid, "message": "Tôi bị đau bụng"}).json()
        assert q["loai"] == "cau_hoi" and q["loai_cau_hoi"] == "lam_ro"
        q = c.post("/api/symptoms/message", json={"session_id": sid, "message": "phía dưới rốn, đau quặn"}).json()
        assert q["loai"] == "cau_hoi" and q["goi_y_tra_loi"] == ["Có", "Không", "Không chắc"]
        for _ in range(8):
            if q["loai"] == "ket_qua":
                break
            q = c.post("/api/symptoms/message", json={"session_id": sid, "message": "Không chắc"}).json()
        assert q["loai"] == "ket_qua"
        ti = q["thong_tin_tiep_nhan"]
        assert ti["thoi_gian"] and ti["muc_do"] == "vừa" and "Đái tháo đường" in ti["benh_nen"] and ti["trieu_chung_chinh"]
        assert q["muc_khan_cap"]["muc"] in {"theo_doi", "can_danh_gia_som"} and q["muc_khan_cap"]["huong_dan"]
        assert all("mo_ta" in d for d in q["danh_sach_benh"])
        upd = c.post("/api/symptoms/intake", json={"session_id": sid, "duration": "1 tuần", "severity": "nang"}).json()
        assert upd["da_luu"] and upd["thong_tin_tiep_nhan"]["muc_do"] == "nặng"


def test_api_emergency_mental_health_message(tmp_path, monkeypatch):
    with _client(tmp_path, monkeypatch) as c:
        sid = c.post("/api/symptoms/start", json={"age": 25, "sex": ""}).json()["session_id"]
        r = c.post("/api/symptoms/message", json={"session_id": sid, "message": "Tôi muốn tự tử"}).json()
        assert r["loai"] == "canh_bao_cap_cuu" and r["nhom_canh_bao"] == "tam_ly" and "115" in r["tin_nhan"]
        assert "danh_sach_benh" not in r


def test_api_intake_requires_session_owner(tmp_path, monkeypatch):
    with _client(tmp_path, monkeypatch) as c:
        r = c.post("/api/symptoms/intake", json={"session_id": "khong-ton-tai"})
        assert r.status_code == 404

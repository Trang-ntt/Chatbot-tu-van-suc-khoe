"""Nhánh chatbot: phân tích triệu chứng khách và trợ lý cá nhân."""
import json
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..db import connect
from ..analytics import analyze_series
from ..deps import current_user, only_user
from ..symptom_engine import bot
from ..symptom_engine import conversation

router = APIRouter()
MAX_CHAT_TEXT = 2000


class SymptomStart(BaseModel):
    age: int = Field(ge=1, le=119)
    sex: str = ""
    duration: str = Field(default="", max_length=120)
    severity: str = ""
    conditions: list[str] = Field(default_factory=list, max_length=12)


class IntakeUpdate(BaseModel):
    session_id: str
    duration: str = Field(default="", max_length=120)
    severity: str = ""
    conditions: list[str] = Field(default_factory=list, max_length=12)
    no_conditions: bool = False


class ChatMessage(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=MAX_CHAT_TEXT)


def _sex(value: str) -> str:
    s = (value or "").strip().lower()
    if s in {"nam", "male", "m"}:
        return "nam"
    if s in {"nữ", "nu", "female", "f"}:
        return "nu"
    return "khong_ro"


_HUONG_DAN_MUC = {
    "khan_cap": "Có dấu hiệu có thể nguy hiểm: hãy gọi cấp cứu (115 tại Việt Nam) hoặc đến cơ sở y tế gần nhất ngay, không chờ chatbot.",
    "can_danh_gia_som": "Nên đi khám trong 24 giờ tới (hoặc sớm nhất có thể). Nếu triệu chứng nặng lên, hãy gọi cấp cứu ngay.",
    "theo_doi": "Có thể theo dõi tại nhà: nghỉ ngơi, ghi lại diễn biến và đi khám nếu triệu chứng kéo dài, nặng lên hoặc xuất hiện dấu hiệu mới.",
}
_THONG_TIN_CAN = (("thoi_gian", "bắt đầu từ khi nào"), ("muc_do", "mức độ nhẹ/vừa/nặng"), ("benh_nen", "bệnh nền (nếu có)"))


def _new_session(owner_id: Optional[int], age: int, sex: str, thong_tin: Optional[dict] = None) -> str:
    sid = uuid.uuid4().hex
    state = {"tuoi": age, "gioi": sex, "co": [], "khong": [], "da_hoi": [],
             "so_cau_hoi": 0, "cau_hoi_dang_cho": None, "canh_bao": False,
             "muc_canh_bao": None, "canh_bao_chi_tiet": None, "messages": [],
             "title": "Cuộc trò chuyện mới", "thong_tin": thong_tin or {},
             "chinh": None, "lam_ro_nhom": None}
    with connect() as db:
        db.execute(
            "INSERT INTO chat_sessions(id,owner_id,age,sex,state_json) VALUES(?,?,?,?,?)",
            (sid, owner_id, age, sex, json.dumps(state, ensure_ascii=False))
        )
    return sid


def _thieu_thong_tin(state):
    ti = state.get("thong_tin", {})
    thieu = []
    for khoa, nhan in _THONG_TIN_CAN:
        if khoa == "benh_nen":
            if not ti.get("benh_nen") and not ti.get("khong_benh_nen"):
                thieu.append(nhan)
        elif not ti.get(khoa):
            thieu.append(nhan)
    return thieu


def _tom_tat_tiep_nhan(state):
    ti = state.get("thong_tin", {})
    muc = {"nhe": "nhẹ", "vua": "vừa", "nang": "nặng"}
    chinh = state.get("chinh")
    return {
        "tuoi": state["tuoi"], "nhom_tuoi": bot.nhom_tuoi(state["tuoi"]),
        "gioi": {"nam": "Nam", "nu": "Nữ"}.get(state["gioi"], "Chưa khai báo"),
        "trieu_chung_chinh": bot.ten_tc(chinh) if chinh is not None else None,
        "thoi_gian": ti.get("thoi_gian"), "khoi_phat": ti.get("khoi_phat"),
        "muc_do": muc.get(ti.get("muc_do")),
        "benh_nen": ti.get("benh_nen") or ([] if not ti.get("khong_benh_nen") else ["Không có bệnh nền (theo bạn khai báo)"]),
        "con_thieu": _thieu_thong_tin(state),
    }


def _muc_khan_cap(state, ranking):
    kq = bot.danh_gia_muc_do(state.get("canh_bao_chi_tiet"), state["tuoi"], state.get("thong_tin"),
                             set(state["co"]), ranking)
    kq["huong_dan"] = _HUONG_DAN_MUC[kq["muc"]]
    return kq


def _result(state):
    confirmed = set(state["co"])
    denied = set(state["khong"])
    kq = bot.xep_hang(confirmed, denied, state["tuoi"], state["gioi"])
    diseases = []
    for score, idx in kq[:5]:
        original = bot.BENH[idx]
        diseases.append({
            "ten": bot.VI_BENH.get(original, original),
            "ten_goc": original,
            "diem_phu_hop": round(score * 100, 2),
            "mo_ta": bot.mo_ta_benh(original),
            **bot.thong_tin_tuoi(original, state["tuoi"], state["gioi"]),
            **bot.giai_thich_benh(idx, confirmed, denied)
        })
    khan = _muc_khan_cap(state, kq)
    if khan["muc"] == "can_danh_gia_som" and state.get("muc_canh_bao") is None:
        state["muc_canh_bao"] = "can_danh_gia_som"
    return {
        "loai": "ket_qua",
        "trieu_chung_co": [bot.ten_tc(i) for i in sorted(confirmed)],
        "trieu_chung_khong": [bot.ten_tc(i) for i in sorted(denied)],
        "danh_sach_benh": diseases,
        "nhom_tuoi_nguoi_dung": bot.nhom_tuoi(state["tuoi"]),
        "thong_tin_tiep_nhan": _tom_tat_tiep_nhan(state),
        "muc_khan_cap": khan,
        "tu_van": conversation.symptom_advice([bot.ten_tc(i) for i in sorted(confirmed)], state["tuoi"]),
        "canh_bao": state["canh_bao"],
        "muc_canh_bao": state["muc_canh_bao"],
        "loi_khuyen": (
            "Điểm phù hợp là điểm xếp hạng tương đối của mô hình, không phải xác suất mắc bệnh "
            "thực tế hay chẩn đoán. Tần suất triệu chứng trong phần giải thích là tần suất có điều kiện "
            "trong dữ liệu huấn luyện, không chứng minh quan hệ nhân quả. Không tự dùng thuốc dựa trên kết quả."
        )
    }


def _continue(state):
    ranking = bot.xep_hang(set(state["co"]), set(state["khong"]), state["tuoi"], state["gioi"])
    state["da_hoi"] = sorted(set(state["da_hoi"]) | set(state["co"]) | set(state["khong"]))
    if state["so_cau_hoi"] >= 5:
        return _result(state)
    idx = bot.cau_hoi_tiep(ranking, set(state["da_hoi"]), state.get("chinh"), state["gioi"], state["tuoi"])
    if idx is None:
        return _result(state)
    state["da_hoi"].append(idx)
    state["cau_hoi_dang_cho"] = idx
    state["so_cau_hoi"] += 1
    resp = {"loai": "cau_hoi", "tin_nhan": f"Bạn có gặp triệu chứng “{bot.ten_tc(idx)}” không?",
            "ly_do_cau_hoi": bot.giai_thich_cau_hoi(ranking, idx),
            "goi_y_tra_loi": ["Có", "Không", "Không chắc"],
            "tien_do": {"da_hoi": state["so_cau_hoi"], "toi_da": 5}}
    thieu = _thieu_thong_tin(state)
    if thieu and state["so_cau_hoi"] == 1:
        resp["goi_y_bo_sung"] = ("Nếu tiện, hãy cho mình biết thêm: " + ", ".join(thieu) +
                                 ". Thông tin này giúp đánh giá mức độ khẩn cấp chính xác hơn.")
    return resp


_TRA_LOI_NHOM = {
    "abdominal": (("tren", "thuong vi", "da day", "bao tu"), "upper abdominal pain",
                  ("duoi", "ha vi"), "lower abdominal pain", ("quan", "du doi", "tung con", "nhoi"), "sharp abdominal pain"),
    "chest": (("nhoi",), "sharp chest pain", ("tuc", "nang", "de", "ep", "bop"), "chest tightness", ("nong", "rat"), "burning chest pain"),
    "back": (("tren", "giua"), "back pain", ("thac lung", "duoi", "eo", "hong"), "low back pain"),
}


def _giai_nhom(nhom, text):
    """Ánh xạ câu trả lời làm rõ vị trí/tính chất đau thành một mã triệu chứng cụ thể."""
    t = bot.norm(text)
    cau = _TRA_LOI_NHOM.get(nhom)
    if not cau:
        return None
    for k in range(0, len(cau), 2):
        if any(w in t for w in cau[k]):
            return bot.TCS.index(cau[k + 1])
    return None


def _cap_nhat_tiep_nhan(state, message, chi_tiet):
    state["thong_tin"] = bot.hop_nhat_thong_tin(state.get("thong_tin"), bot.trich_thong_tin(message))
    if state.get("chinh") is None and chi_tiet["thu_tu"]:
        state["chinh"] = chi_tiet["thu_tu"][0]


def _process(state, message):
    chi_tiet = bot.trich_chi_tiet(message)
    found, absent = set(chi_tiet["co"]), set(chi_tiet["khong"])
    # Trả lời cho câu hỏi làm rõ (đau bụng ở đâu...) khi người dùng chỉ nói vị trí/tính chất.
    cho = state.get("lam_ro_nhom")
    if cho and not found:
        idx = _giai_nhom(cho, message)
        if idx is not None:
            found.add(idx)
            chi_tiet["thu_tu"].append(idx)
    if found:
        state["lam_ro_nhom"] = None
    _cap_nhat_tiep_nhan(state, message, chi_tiet)
    state["co"] = sorted((set(state["co"]) | found) - absent)
    state["khong"] = sorted((set(state["khong"]) | absent) - set(state["co"]))
    chi_tiet_cb = bot.phan_loai_canh_bao_chi_tiet(message)
    warning = chi_tiet_cb["muc"] if chi_tiet_cb else None
    if warning == "khan_cap":
        state["canh_bao"] = True
    if warning and (state["muc_canh_bao"] is None or warning == "khan_cap"):
        state["muc_canh_bao"] = warning
        state["canh_bao_chi_tiet"] = chi_tiet_cb
    # Cụm mơ hồ (đau bụng, đau ngực, đau lưng): hỏi làm rõ trước khi xếp hạng.
    if chi_tiet["mo_ho"] and not (set(state["co"]) & {i for _, ids in chi_tiet["mo_ho"] for i in ids}):
        nhom = chi_tiet["mo_ho"][0][0]
        state["lam_ro_nhom"] = nhom
        state["cau_hoi_dang_cho"] = None
        return {"loai": "cau_hoi", "loai_cau_hoi": "lam_ro", "tin_nhan": bot.hoi_lam_ro_nhom(nhom),
                "ly_do_cau_hoi": "Vị trí và tính chất cơn đau quyết định nhóm bệnh cần cân nhắc nên mình hỏi rõ trước khi đối chiếu.",
                "goi_y_tra_loi": []}
    if not found and not absent:
        intent = conversation.conversational_intent(message)
        if intent == "advice" and state["co"]:
            return {
                "loai": "tu_van",
                "tin_nhan": "Dựa trên những triệu chứng bạn đã kể, đây là một số gợi ý chăm sóc hỗ trợ chung:",
                "tu_van": conversation.symptom_advice(
                    [bot.ten_tc(i) for i in sorted(set(state["co"]))], state["tuoi"]
                )
            }
        if intent == "explain" and state["co"]:
            result = _result(state)
            result["loai"] = "ket_qua_tham_khao_tam_thoi"
            result["tin_nhan"] = "Đây là bảng đối chiếu tạm thời từ các triệu chứng hiện đã ghi nhận; câu hỏi phân biệt vẫn có thể giúp làm rõ thêm."
            return result
        ti = bot.trich_thong_tin(message)
        if ti and state["co"] and intent == "unknown":
            # Người dùng chỉ bổ sung thời gian/mức độ/bệnh nền: ghi nhận rồi tiếp tục hỏi phân biệt.
            resp = _continue(state)
            resp["tin_nhan_ghi_nhan"] = "Mình đã ghi nhận thông tin bổ sung của bạn."
            return resp
        reply = conversation.conversational_reply(
            message, state["tuoi"], bot.nhom_tuoi(state["tuoi"]), bool(state["co"])
        )
        return reply or {"loai": "chua_hieu", "tin_nhan":
                "Mình chưa nhận diện được triệu chứng cụ thể. Bạn có thể kể bằng lời tự nhiên: vị trí khó chịu, triệu chứng, bắt đầu từ khi nào và mức độ ảnh hưởng nhé."}
    if not state["co"]:
        return {"loai": "chua_hieu", "tin_nhan":
                "Mình đã ghi nhận những triệu chứng bạn phủ nhận, nhưng cần ít nhất một triệu chứng bạn đang gặp để đối chiếu dữ liệu bệnh. Bạn đang khó chịu điều gì?"}
    return _continue(state)


def _load_session(session_id, owner_id):
    with connect() as db:
        row = db.execute("SELECT * FROM chat_sessions WHERE id=?", (session_id,)).fetchone()
    if not row or row["owner_id"] != owner_id:
        raise HTTPException(404, "Không tìm thấy phiên trò chuyện hoặc bạn không có quyền truy cập.")
    session_age = datetime.now(timezone.utc) - datetime.fromisoformat(
        row["created_at"].replace(" ", "T") + "+00:00"
    )
    # Guest sessions expire sooner; authenticated history remains available for 90 days.
    expiry = timedelta(hours=12) if owner_id is None else timedelta(days=90)
    if session_age > expiry:
        raise HTTPException(410, "Phiên trò chuyện đã hết hạn. Hãy bắt đầu phiên mới.")
    return json.loads(row["state_json"])


def _save(session_id, state, owner_id):
    with connect() as db:
        cursor = db.execute(
            "UPDATE chat_sessions SET state_json=?,updated_at=CURRENT_TIMESTAMP "
            "WHERE id=? AND owner_id IS ?",
            (json.dumps(state, ensure_ascii=False), session_id, owner_id)
        )
    if not cursor.rowcount:
        raise HTTPException(404, "Không tìm thấy phiên trò chuyện hoặc bạn không có quyền truy cập.")


def _message(session_id, owner_id, message):
    state = _load_session(session_id, owner_id)
    text = message.strip()
    if not text:
        raise HTTPException(400, "Bạn hãy nhập nội dung trước khi gửi.")

    state.setdefault("messages", []).append({"role": "user", "content": text})
    if state.get("title") == "Cuộc trò chuyện mới":
        state["title"] = text[:52] + ("…" if len(text) > 52 else "")

    # Đánh giá khẩn cấp luôn chạy TRƯỚC khi hiểu câu trả lời có/không hoặc xếp hạng bệnh.
    chi_tiet_cb = bot.phan_loai_canh_bao_chi_tiet(text)
    warning = chi_tiet_cb["muc"] if chi_tiet_cb else None
    if warning == "khan_cap":
        state["canh_bao"] = True
        state["muc_canh_bao"] = "khan_cap"
        state["canh_bao_chi_tiet"] = chi_tiet_cb
        state["cau_hoi_dang_cho"] = None
        tam_ly = chi_tiet_cb["nhom"] == "tam_ly"
        response = {
            "loai": "canh_bao_cap_cuu",
            "muc_canh_bao": "khan_cap",
            "nhom_canh_bao": chi_tiet_cb["nhom"],
            "ly_do_canh_bao": chi_tiet_cb["ly_do"],
            "tin_nhan": ("Mình rất lo cho bạn và mình ở đây. Hãy nói ngay với người thân bên cạnh hoặc gọi cấp cứu (115 tại Việt Nam), "
                         "đến cơ sở y tế gần nhất; không chờ chatbot hỏi tiếp hay hoàn tất phân tích."
                         if tam_ly else
                         "Mình phát hiện dấu hiệu có thể nguy hiểm. Hãy gọi cấp cứu (115 tại Việt Nam) hoặc đến cơ sở y tế gần nhất ngay; không chờ chatbot hỏi tiếp hay hoàn tất phân tích."),
            "canh_bao_cap_cuu": ("Ưu tiên an toàn: không ở một mình, đưa các vật có thể gây hại ra xa và gọi người thân hoặc cấp cứu ngay."
                                 if tam_ly else
                                 "Ưu tiên an toàn: gọi cấp cứu tại địa phương hoặc nhờ người bên cạnh đưa đến cơ sở y tế ngay. Không tự lái xe nếu đang choáng, ngất hoặc khó thở nặng.")
        }
        state["messages"].append({"role": "assistant", "response": response})
        _save(session_id, state, owner_id)
        return response

    if warning == "can_danh_gia_som":
        state["muc_canh_bao"] = "can_danh_gia_som"
        state["canh_bao_chi_tiet"] = chi_tiet_cb

    waiting = state.get("cau_hoi_dang_cho")
    if waiting is not None:
        answer = bot.tra_loi_co_khong(text)
        if answer is not None:
            (state["co"] if answer else state["khong"]).append(waiting)
            state["co"] = sorted(set(state["co"]) - set(state["khong"]))
            state["khong"] = sorted(set(state["khong"]))
            state["cau_hoi_dang_cho"] = None
            response = _continue(state)
        elif bot.tra_loi_khong_chac(text):
            state["cau_hoi_dang_cho"] = None
            response = _continue(state)
        else:
            state["cau_hoi_dang_cho"] = None
            response = _process(state, text)
    else:
        response = _process(state, text)

    if warning == "can_danh_gia_som":
        response["canh_bao_danh_gia_som"] = (
            "Bạn mô tả dấu hiệu cần được nhân viên y tế đánh giá sớm"
            + (f" ({chi_tiet_cb['ly_do'].lower()})" if chi_tiet_cb else "") + ". Nếu triệu chứng nặng lên, "
            "xuất hiện khó thở dữ dội, đau ngực dữ dội, ngất hoặc dấu hiệu đột quỵ, hãy gọi cấp cứu ngay."
        )
    state["messages"].append({"role": "assistant", "response": response})
    _save(session_id, state, owner_id)
    return response

def _personal_context(user_id):
    with connect() as db:
        profile = db.execute(
            "SELECT full_name,birth_date,sex,height_cm,medical_history,health_goals FROM profiles WHERE user_id=?",
            (user_id,)
        ).fetchone()
        rows = db.execute(
            "SELECT metric,value,secondary_value,unit,measured_at FROM metrics WHERE user_id=? "
            "ORDER BY measured_at DESC,id DESC LIMIT 20", (user_id,)
        ).fetchall()
    grouped = {}
    for row in rows:
        grouped.setdefault(row["metric"], []).append(dict(row))
    notes = []
    insights = []
    with connect() as db:
        configured_limits = {
            row["metric"]: dict(row) for row in db.execute(
                "SELECT * FROM thresholds WHERE user_id=?", (user_id,)
            ).fetchall()
        }
    for metric, values in grouped.items():
        latest = values[0]
        label = {"blood_pressure": "huyết áp", "weight": "cân nặng", "glucose": "đường huyết",
                 "heart_rate": "nhịp tim", "sleep": "giấc ngủ"}.get(metric, metric)
        value = str(latest["value"])
        if latest["secondary_value"] is not None:
            value += "/" + str(latest["secondary_value"])
        notes.append(f"{label} gần nhất: {value} {latest['unit']} ({latest['measured_at']}).")
        ordered = list(reversed(values))
        analysis = analyze_series([row["value"] for row in ordered])
        limit = configured_limits.get(metric)
        outside = False
        if limit:
            outside = (
                (limit["min_value"] is not None and latest["value"] < limit["min_value"]) or
                (limit["max_value"] is not None and latest["value"] > limit["max_value"]) or
                (metric == "blood_pressure" and latest["secondary_value"] is not None and (
                    (limit["min_secondary"] is not None and latest["secondary_value"] < limit["min_secondary"]) or
                    (limit["max_secondary"] is not None and latest["secondary_value"] > limit["max_secondary"])
                ))
            )
        insights.append({
            "metric": metric,
            "label": label,
            "latest_value": value,
            "unit": latest["unit"],
            "record_count": analysis["count"],
            "trend": analysis["trend"],
            "explanation": analysis["explanation"],
            "outside_personal_threshold": outside
        })
    profile_summary = ""
    if profile:
        parts = []
        if profile["sex"]:
            parts.append("giới tính khai báo: " + profile["sex"])
        if profile["health_goals"]:
            parts.append("mục tiêu: " + profile["health_goals"])
        if parts:
            profile_summary = "Hồ sơ cá nhân — " + "; ".join(parts) + ". "
    return {
        "profile": dict(profile) if profile else {},
        "latest_metrics": grouped,
        "health_insights": insights,
        "summary": profile_summary + (" ".join(notes) if notes else "Chưa có chỉ số sức khỏe được ghi nhận.")
    }




@router.get("/api/symptoms/catalog")
def symptom_catalog():
    return [{"id": i, "name": bot.ten_tc(i)} for i in range(len(bot.TCS))]


@router.get("/api/symptoms/nlp-status")
def symptom_nlp_status():
    return bot.semantic_nlp.semantic_status()

@router.post("/api/symptoms/start")
def start_guest_symptom(x: SymptomStart):
    sid = _new_session(None, x.age, _sex(x.sex), _intake_from_form(x.duration, x.severity, x.conditions, False))
    return {"session_id": sid, "tin_nhan": "Mình đã sẵn sàng. Bạn hãy mô tả triệu chứng chính, bắt đầu từ khi nào và mức độ ra sao nhé.",
            "che_do": "guest"}


_MUC_DO = {"nhe": "nhe", "nhẹ": "nhe", "vua": "vua", "vừa": "vua", "nang": "nang", "nặng": "nang"}


def _intake_from_form(duration, severity, conditions, no_conditions):
    ti = {}
    if duration.strip():
        ti = bot.hop_nhat_thong_tin(ti, bot.trich_thong_tin(duration))
        ti.setdefault("thoi_gian", duration.strip())
    if _MUC_DO.get(severity.strip().lower()):
        ti["muc_do"] = _MUC_DO[severity.strip().lower()]
    chuan = []
    for c in conditions:
        c = c.strip()[:60]
        if c:  # chuẩn hóa về tên bệnh nền chuẩn nếu nhận ra, nếu không giữ nguyên chữ người dùng nhập
            chuan.extend(bot.trich_thong_tin(c).get("benh_nen") or [c])
    if chuan:
        ti["benh_nen"] = sorted(set(chuan))
    elif no_conditions:
        ti["khong_benh_nen"] = True
    return ti


def _update_intake(session_id, owner_id, x):
    state = _load_session(session_id, owner_id)
    state["thong_tin"] = bot.hop_nhat_thong_tin(
        state.get("thong_tin"), _intake_from_form(x.duration, x.severity, x.conditions, x.no_conditions))
    _save(session_id, state, owner_id)
    return {"da_luu": True, "thong_tin_tiep_nhan": _tom_tat_tiep_nhan(state)}


@router.post("/api/symptoms/intake")
def guest_intake(x: IntakeUpdate):
    return _update_intake(x.session_id, None, x)


@router.post("/api/assistant/intake")
def personal_intake(x: IntakeUpdate, u=Depends(only_user)):
    return _update_intake(x.session_id, u["id"], x)


@router.post("/api/symptoms/message")
def guest_symptom_message(x: ChatMessage):
    return _message(x.session_id, None, x.message)


@router.post("/api/assistant/start")
def start_personal_assistant(u=Depends(only_user)):
    context = _personal_context(u["id"])
    profile = context["profile"]
    age = None
    if profile.get("birth_date"):
        try:
            born = date.fromisoformat(profile["birth_date"])
            today = date.today()
            age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        except ValueError:
            age = None
    if age is None:
        raise HTTPException(400, "Hãy cập nhật ngày sinh trong Hồ sơ cá nhân để chatbot có thể hiển thị nhóm tuổi. Giới tính có thể để trống nếu bạn không muốn khai báo.")
    seed = bot.trich_thong_tin(profile.get("medical_history") or "")
    sid = _new_session(u["id"], age, _sex(profile.get("sex", "")),
                       {"benh_nen": seed["benh_nen"]} if seed.get("benh_nen") else {})
    return {"session_id": sid, "tin_nhan":
            "Mình đã kết nối với hồ sơ và các chỉ số mới nhất của tài khoản bạn. Bạn có thể hỏi về xu hướng hoặc mô tả triệu chứng.",
            "health_context": context["summary"], "che_do": "personal"}


@router.get("/api/assistant/sessions")
def list_personal_chat_sessions(u=Depends(only_user)):
    with connect() as db:
        rows = db.execute(
            "SELECT id,state_json,created_at,updated_at FROM chat_sessions "
            "WHERE owner_id=? AND created_at >= datetime('now','-90 days') "
            "ORDER BY updated_at DESC LIMIT 30", (u["id"],)
        ).fetchall()
    sessions = []
    for row in rows:
        state = json.loads(row["state_json"])
        sessions.append({
            "session_id": row["id"],
            "title": state.get("title", "Cuộc trò chuyện mới"),
            "updated_at": row["updated_at"],
            "message_count": len(state.get("messages", []))
        })
    return sessions


@router.get("/api/assistant/sessions/{session_id}")
def get_personal_chat_session(session_id: str, u=Depends(only_user)):
    state = _load_session(session_id, u["id"])
    return {
        "session_id": session_id,
        "title": state.get("title", "Cuộc trò chuyện"),
        "age_group": bot.nhom_tuoi(state["tuoi"]),
        "messages": state.get("messages", [])
    }


@router.post("/api/assistant/message")
def personal_assistant_message(x: ChatMessage, u=Depends(only_user)):
    response = _message(x.session_id, u["id"], x.message)
    context = _personal_context(u["id"])
    response["health_context"] = context["summary"]
    response["health_insights"] = context["health_insights"]
    response["boi_canh_chi_so"] = (
        "Các chỉ số sức khỏe được dùng để tóm tắt xu hướng và đối chiếu ngưỡng cá nhân đã cài đặt. "
        "Bộ dữ liệu huấn luyện bệnh hiện tại chỉ chứa triệu chứng, không chứa các chỉ số này; "
        "vì vậy chúng không được đưa vào phép xếp hạng bệnh và không thể tự xác nhận một chẩn đoán."
    )
    if response.get("loai") == "chua_hieu":
        response["loai"] = "tu_van_ca_nhan"
        if context["health_insights"]:
            response["tin_nhan"] = (
                "Mình chưa nhận diện được triệu chứng trong câu hỏi. Dưới đây là phân tích xu hướng "
                "từ các số đo bạn đã lưu. Đây là thống kê theo dữ liệu cá nhân, không phải kết luận y khoa."
            )
        else:
            response["tin_nhan"] = (
                "Bạn chưa có đủ số đo để mình phân tích xu hướng. Hãy vào mục Nhập chỉ số để ghi nhận "
                "huyết áp, cân nặng, đường huyết, nhịp tim hoặc giấc ngủ."
            )
    response["goi_y_chuc_nang"] = [
        {"label": "Xem xu hướng sức khỏe", "href": "#trends"},
        {"label": "Ghi chỉ số mới", "href": "#metrics"},
        {"label": "Đặt yêu cầu khám", "href": "#appointments"},
        {"label": "Quản lý thuốc và nhắc uống", "href": "#medications"}
    ]
    response["luu_y"] = (
        "Chatbot chỉ hỗ trợ tham khảo và hiển thị dữ liệu bạn đã nhập; không chẩn đoán, "
        "không kê đơn và không thay thế nhân viên y tế."
    )
    # Store the complete, owner-scoped assistant response so restored history matches the live chat.
    with connect() as db:
        row = db.execute("SELECT state_json FROM chat_sessions WHERE id=? AND owner_id=?",
                         (x.session_id, u["id"])).fetchone()
        if row:
            state = json.loads(row["state_json"])
            if state.get("messages") and state["messages"][-1].get("role") == "assistant":
                state["messages"][-1]["response"] = response
                db.execute("UPDATE chat_sessions SET state_json=? WHERE id=? AND owner_id=?",
                           (json.dumps(state, ensure_ascii=False), x.session_id, u["id"]))
    return response

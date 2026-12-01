"""Natural-language conversation helpers for the symptom-support chatbot.

This module does not diagnose or prescribe. Disease ranking remains in bot.py;
this layer makes the dialogue clearer and provides conservative self-care guidance.
"""
import re
import unicodedata


def _norm(value: str) -> str:
    value = unicodedata.normalize("NFD", str(value or "").lower())
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn").replace("đ", "d")
    return re.sub(r"\s+", " ", value).strip()


def conversational_intent(message: str) -> str:
    text = _norm(message)
    if re.search(r"^(xin chao|chao|hello|hi|alo|chao ban)(\b|$)", text):
        return "greeting"
    if any(x in text for x in ("ban la ai", "ban co the lam gi", "ban co the giup gi", "ban co the tu van", "tu van cho toi", "giup duoc gi", "ban giup duoc gi", "huong dan toi", "cach su dung")):
        return "capabilities"
    if any(x in text for x in ("cam on", "cam on ban", "thanks")):
        return "thanks"
    if any(x in text for x in ("tam biet", "hen gap lai", "toi di day")):
        return "farewell"
    if any(x in text for x in ("toi nen lam gi", "nen lam gi bay gio", "bay gio sao", "gio toi phai lam gi", "tu van giup", "loi khuyen", "cach cham soc", "xu tri the nao")):
        return "advice"
    if any(x in text for x in ("vi sao lai", "tai sao lai", "giai thich ket qua", "benh nao", "ket qua cua toi")):
        return "explain"
    if any(x in text for x in ("chi so", "huyet ap", "duong huyet", "nhip tim", "can nang", "giac ngu")):
        return "metrics"
    return "unknown"


def _has_phrase(text: str, phrases: tuple[str, ...]) -> bool:
    return any(re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", text)
               for phrase in phrases)


def symptom_advice(symptom_names: list[str], age: int) -> dict:
    """Return cautious, non-drug self-care and escalation advice by symptom cluster."""
    names = " ".join(_norm(x) for x in symptom_names)
    advice = []
    if _has_phrase(names, ("sot", "fever", "nong nguoi")):
        advice += [
            "Nghỉ ngơi, duy trì uống nước phù hợp nếu bạn không được nhân viên y tế dặn hạn chế dịch, và theo dõi nhiệt độ cũng như diễn biến triệu chứng.",
            "Ghi lại thời điểm bắt đầu sốt và các triệu chứng đi kèm để trao đổi với nhân viên y tế."
        ]
    if _has_phrase(names, ("ho", "dau hong", "nghet mui", "chay mui", "kho tho", "hut hoi")):
        advice += [
            "Nghỉ ngơi, uống nước phù hợp nếu không bị dặn hạn chế dịch, và tránh khói thuốc, bụi hoặc tác nhân làm kích ứng đường hô hấp.",
            "Theo dõi nhịp thở, mức độ ho và khả năng ăn uống, sinh hoạt."
        ]
    if _has_phrase(names, ("tieu chay", "non", "buon non", "dau bung")):
        advice += [
            "Nếu nôn hoặc tiêu chảy, chú ý bù nước và điện giải bằng dung dịch phù hợp theo hướng dẫn sử dụng.",
            "Theo dõi lượng nước tiểu, tình trạng khát/khô miệng và khả năng giữ được nước."
        ]
    if _has_phrase(names, ("dau dau", "chong mat", "choang")):
        advice += [
            "Tạm nghỉ ở nơi an toàn, tránh lái xe hoặc vận hành máy móc khi còn chóng mặt.",
            "Ghi nhận thời điểm khởi phát, mức độ đau và các dấu hiệu đi kèm."
        ]
    if _has_phrase(names, ("phat ban", "ngua", "noi me day", "sung moi", "sung luoi")):
        advice += [
            "Tránh gãi và tránh tự thử sản phẩm mới có thể làm kích ứng thêm; ghi lại yếu tố xuất hiện trước triệu chứng."
        ]
    if not advice:
        advice = [
            "Nghỉ ngơi, theo dõi diễn biến và ghi lại thời điểm bắt đầu cũng như yếu tố làm triệu chứng tăng hoặc giảm.",
            "Không tự dùng thuốc hoặc ngừng thuốc đang được kê chỉ dựa trên gợi ý của chatbot."
        ]

    if age < 18:
        age_note = "Bạn thuộc nhóm trẻ em/thanh thiếu niên; nên trao đổi với cha mẹ/người chăm sóc và nhân viên y tế khi triệu chứng kéo dài, nặng lên hoặc ảnh hưởng ăn uống, sinh hoạt."
    elif age >= 65:
        age_note = "Ở nhóm tuổi từ 65 trở lên, nên thận trọng hơn và liên hệ nhân viên y tế sớm nếu triệu chứng mới xuất hiện, kéo dài hoặc nặng lên."
    else:
        age_note = "Nhóm tuổi được dùng để trình bày bối cảnh tham khảo; không tự loại trừ bệnh và không làm thay đổi điểm xếp hạng của mô hình."

    return {
        "tom_tat": "Các gợi ý dưới đây là chăm sóc hỗ trợ chung theo triệu chứng được bạn mô tả, không phải phác đồ điều trị.",
        "goi_y_cham_soc": list(dict.fromkeys(advice)),
        "luu_y_nhom_tuoi": age_note,
        "dau_hieu_can_kham": "Hãy liên hệ cơ sở y tế nếu triệu chứng nặng lên, kéo dài, tái diễn hoặc khiến bạn khó ăn uống, ngủ nghỉ hay sinh hoạt. Nếu khó thở dữ dội, đau ngực dữ dội, ngất, co giật, yếu liệt đột ngột hoặc dấu hiệu cấp cứu khác, hãy gọi cấp cứu ngay."
    }


def conversational_reply(message: str, age: int, age_group: str, has_symptoms: bool) -> dict | None:
    intent = conversational_intent(message)
    if intent == "greeting":
        return {
            "loai": "tro_chuyen",
            "tin_nhan": "Chào bạn! Mình có thể lắng nghe mô tả triệu chứng, hỏi thêm từng câu để làm rõ, đối chiếu với bộ dữ liệu bệnh hiện có và gợi ý bước chăm sóc an toàn. Bạn đang khó chịu ở đâu, bắt đầu từ khi nào?"
        }
    if intent == "capabilities":
        return {
            "loai": "tro_chuyen",
            "tin_nhan": "Bạn cứ kể tự nhiên như đang nhắn tin: triệu chứng gì, bắt đầu khi nào, mức độ ra sao và có dấu hiệu nào đi kèm. Mình sẽ nhận diện triệu chứng, hỏi câu phân biệt khi cần, giải thích kết quả tham khảo và nhắc khi có dấu hiệu cần đi khám. Mình không thay thế bác sĩ."
        }
    if intent == "thanks":
        return {"loai": "tro_chuyen", "tin_nhan": "Không có gì. Nếu còn điều gì khiến bạn lo lắng, cứ nhắn tiếp nhé."}
    if intent == "farewell":
        return {"loai": "tro_chuyen", "tin_nhan": "Chúc bạn luôn khỏe. Nếu triệu chứng nặng lên hoặc xuất hiện dấu hiệu nguy hiểm, hãy liên hệ cơ sở y tế thay vì chờ chatbot."}
    if intent == "advice" and not has_symptoms:
        return {
            "loai": "tro_chuyen",
            "tin_nhan": "Mình muốn đưa lời khuyên đúng với tình trạng của bạn. Bạn hãy kể triệu chứng cụ thể, thời gian xuất hiện và mức độ ảnh hưởng nhé."
        }
    if intent == "metrics":
        return {
            "loai": "hoi_chi_so",
            "tin_nhan": "Mình có thể xem xu hướng và đối chiếu với ngưỡng cá nhân bạn đã cài đặt nếu bạn đã đăng nhập và lưu số đo. Tuy nhiên, bộ dữ liệu mô hình hiện tại chỉ có triệu chứng, không có huyết áp, đường huyết, nhịp tim hay cân nặng làm biến đầu vào; vì vậy mình không thể dùng riêng các số đo đó để suy ra bệnh."
        }
    if intent == "explain" and not has_symptoms:
        return {
            "loai": "tro_chuyen",
            "tin_nhan": f"Mình chưa có đủ triệu chứng trong cuộc trò chuyện để giải thích bảng bệnh. Hiện bạn thuộc nhóm {age_group}. Bạn hãy mô tả điều đang gặp phải để mình phân tích từng bước."
        }
    return None

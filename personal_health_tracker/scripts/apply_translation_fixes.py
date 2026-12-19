"""Áp dụng các sửa bản dịch y khoa đã rà soát vào tu_dien.csv và ghi nhật ký thay đổi.

Chỉ sửa cột `vi`; không đổi khóa tiếng Anh (`en`) nên dữ liệu bệnh/triệu chứng gốc giữ nguyên.
Chạy lại nhiều lần an toàn (idempotent).
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DICT = ROOT / "app" / "symptom_engine" / "tu_dien.csv"
LOG = ROOT / "docs" / "NHAT_KY_SUA_DICH.csv"

# (loai, en) -> (vi mới, lý do)
FIXES = {
 # --- Triệu chứng: dịch máy sai trật tự từ / còn sót tiếng Anh ---
 ("trieu_chung","abnormal appearing skin"):("da có biểu hiện bất thường","Sai trật tự từ, khó hiểu"),
 ("trieu_chung","irregular appearing scalp"):("da đầu có biểu hiện bất thường","Sai trật tự từ, khó hiểu"),
 ("trieu_chung","neck mass"):("khối bất thường ở cổ","Sai trật tự từ"),
 ("trieu_chung","neck swelling"):("sưng vùng cổ","Sai trật tự từ"),
 ("trieu_chung","ankle pain"):("đau mắt cá chân","Sai trật tự từ"),
 ("trieu_chung","knee weakness"):("yếu đầu gối","Sai trật tự từ"),
 ("trieu_chung","knee swelling"):("sưng đầu gối","Sai trật tự từ"),
 ("trieu_chung","knee lump or mass"):("khối u hoặc cục ở đầu gối","Còn sót 'or', sai trật tự"),
 ("trieu_chung","knee stiffness or tightness"):("cứng hoặc căng tức đầu gối","Còn sót 'or'"),
 ("trieu_chung","foot or toe swelling"):("sưng bàn chân hoặc ngón chân","Còn sót 'or'"),
 ("trieu_chung","vaginal pain"):("đau âm đạo","Sai trật tự từ"),
 ("trieu_chung","vaginal redness"):("đỏ âm đạo","Sai trật tự từ"),
 ("trieu_chung","neck stiffness or tightness"):("cứng hoặc căng tức cổ","Còn sót 'or'"),
 ("trieu_chung","excessive appetite"):("thèm ăn quá mức","Sai trật tự từ"),
 ("trieu_chung","decreased appetite"):("chán ăn, giảm thèm ăn","Dịch chưa tự nhiên"),
 ("trieu_chung","leg stiffness or tightness"):("cứng hoặc căng tức chân","Còn sót 'or'"),
 ("trieu_chung","muscle stiffness or tightness"):("cứng hoặc căng tức cơ","Còn sót 'or'"),
 ("trieu_chung","joint stiffness or tightness"):("cứng hoặc căng tức khớp","Còn sót 'or'"),
 ("trieu_chung","muscle swelling"):("sưng cơ","Sai trật tự từ"),
 ("trieu_chung","low back weakness"):("yếu vùng thắt lưng","Dịch sai ('Dưới/thắt lưng')"),
 ("trieu_chung","fluid retention"):("giữ nước, ứ dịch","Dịch chưa rõ nghĩa"),
 ("trieu_chung","stiffness all over"):("cứng toàn thân","Sai trật tự từ, còn sót 'or'"),
 ("trieu_chung","back mass or lump"):("khối u hoặc cục ở lưng","Còn sót 'or', sai trật tự"),
 ("trieu_chung","swollen eye"):("sưng mắt","Viết hoa sai, sai trật tự"),
 ("trieu_chung","hip swelling"):("sưng vùng hông","Sai trật tự từ"),
 ("trieu_chung","foot or toe lump or mass"):("khối u hoặc cục ở bàn chân hoặc ngón chân","Còn sót 'or'"),
 ("trieu_chung","low back swelling"):("sưng vùng thắt lưng","Dịch sai ('Dưới/thắt lưng')"),
 ("trieu_chung","hip lump or mass"):("khối u hoặc cục ở hông","Còn sót 'or'"),
 ("trieu_chung","itchy scalp"):("ngứa da đầu","Viết hoa không cần thiết"),
 ("trieu_chung","foot or toe stiffness or tightness"):("cứng hoặc căng tức bàn chân hoặc ngón chân","Còn sót 'or'"),
 ("trieu_chung","hip stiffness or tightness"):("cứng hoặc căng tức hông","Còn sót 'or'"),
 ("trieu_chung","mouth pain"):("đau miệng","Sai trật tự từ"),
 ("trieu_chung","leg lump or mass"):("khối u hoặc cục ở chân","Còn sót 'or'"),
 ("trieu_chung","bleeding in mouth"):("chảy máu trong miệng","Còn sót 'in'"),
 ("trieu_chung","joint swelling"):("sưng khớp","Sai trật tự từ"),
 ("trieu_chung","foot or toe weakness"):("yếu bàn chân hoặc ngón chân","Còn sót 'or'"),
 ("trieu_chung","back stiffness or tightness"):("cứng hoặc căng tức lưng","Còn sót 'or'"),
 ("trieu_chung","skin pain"):("đau da","Sai trật tự từ"),
 ("trieu_chung","low back stiffness or tightness"):("cứng hoặc căng tức vùng thắt lưng","Dịch sai, còn sót 'or'"),
 ("trieu_chung","sore in nose"):("đau hoặc loét trong mũi","Còn sót 'in'"),
 ("trieu_chung","hip weakness"):("yếu hông","Sai trật tự từ"),
 ("trieu_chung","back swelling"):("sưng lưng","Sai trật tự từ"),
 ("trieu_chung","ankle stiffness or tightness"):("cứng hoặc căng tức mắt cá chân","Còn sót 'or'"),
 ("trieu_chung","ankle weakness"):("yếu mắt cá chân","Sai trật tự từ"),
 ("trieu_chung","neck weakness"):("yếu cổ","Sai trật tự từ"),
 ("trieu_chung","feeling ill"):("cảm thấy không khỏe","'Mệt mỏi' trùng với triệu chứng fatigue"),
 ("trieu_chung","coryza"):("sổ mũi","Thuật ngữ quá hàn lâm, người dùng nói 'sổ mũi'"),
 # --- Bệnh: thuật ngữ sai hoặc dễ gây hiểu nhầm ---
 ("benh","fibrocystic breast disease"):("Thay đổi xơ nang tuyến vú (lành tính)","'Bệnh xơ nang' dễ nhầm với cystic fibrosis"),
 ("benh","ganglion cyst"):("Nang bao hoạt dịch (nang hạch gân)","'U nang hạch' dễ hiểu nhầm là hạch bạch huyết"),
 ("benh","heat stroke"):("Say nóng (đột quỵ nhiệt)","'Sốc nhiệt' không phải thuật ngữ chuẩn; bệnh cần cấp cứu"),
 ("benh","hyperosmotic hyperketotic state"):("Tăng đường huyết tăng áp lực thẩm thấu","Dịch lủng củng"),
 ("benh","smoking or tobacco addiction"):("Nghiện thuốc lá (nicotin)","Lặp 'thuốc lá hoặc thuốc lá'"),
 ("benh","celiac disease"):("Bệnh celiac (không dung nạp gluten)","Đưa tên bệnh lên trước"),
 ("benh","acariasis"):("Bệnh do ve, mạt ký sinh","Bỏ 'ghẻ' vì trùng bệnh scabies"),
 ("benh","thalassemia"):("Thalassemia (tan máu bẩm sinh)","Dùng tên gọi phổ biến"),
 ("benh","sepsis"):("Nhiễm trùng huyết","Thống nhất thuật ngữ thông dụng"),
 ("benh","fluid overload"):("Quá tải thể tích dịch","Rõ nghĩa hơn"),
}

def main():
    with DICT.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fields = reader.fieldnames
    old_log = {}
    if LOG.exists():
        with LOG.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                old_log[(r["loai"], r["en"])] = r
    changed = 0
    for r in rows:
        key = (r["loai"], r["en"].strip())
        if key in FIXES:
            new, reason = FIXES[key]
            if r["vi"] != new:
                before = old_log.get(key, {}).get("vi_cu", r["vi"])
                old_log[key] = {"loai": key[0], "en": key[1], "vi_cu": before, "vi_moi": new, "ly_do": reason}
                r["vi"] = new
                changed += 1
    missing = [k for k in FIXES if not any((r["loai"], r["en"].strip()) == k for r in rows)]
    if missing:
        print("KHÔNG TÌM THẤY khóa:", missing); sys.exit(1)
    with DICT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["loai","en","vi_cu","vi_moi","ly_do"]); w.writeheader()
        w.writerows(old_log.values())
    print(f"Đã sửa {changed} mục; nhật ký: {len(old_log)} dòng")

if __name__ == "__main__":
    main()

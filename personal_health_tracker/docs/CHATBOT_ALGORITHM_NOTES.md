# Ghi chú thuật toán chatbot (bản hoàn thiện)

## Luồng một lượt
1. **Khẩn cấp trước tiên** (`bot.phan_loai_canh_bao_chi_tiet`): luật cụm từ + tổ hợp (ví dụ đau ngực + vã mồ hôi, sốt + cứng cổ + đau đầu), xử lý phủ định ("không khó thở") và biến thể đảo từ ("môi sưng"). Nếu khẩn cấp: trả cảnh báo, **không** hỏi tiếp, không liệt kê bệnh. Ý nghĩ tự hại có thông điệp riêng.
2. **Trích xuất triệu chứng** (`bot.trich_chi_tiet`): từ điển + 224 nhóm cách nói đời thường + chính tả gần đúng + PhoBERT (tùy chọn). PhoBERT chỉ trả *mã triệu chứng ứng viên*; không đụng tới xếp hạng bệnh. Phủ định theo phạm vi ("không ho hay đau họng" phủ định cả hai; "không sốt nhưng ho" chỉ phủ định sốt). "họ" ≠ "ho", "đau hông" ≠ "đau họng" khi có dấu.
3. **Tiếp nhận** (`bot.trich_thong_tin`): thời gian, kiểu khởi phát, mức độ, bệnh nền từ câu tự nhiên hoặc form; tuổi/giới từ lúc bắt đầu.
4. **Cụm mơ hồ** (đau bụng/ngực/lưng): hỏi vị trí/tính chất trước khi xếp hạng.
5. **Xếp hạng** (`bot.tinh`, `bot.xep_hang`): Bernoulli Naive Bayes trên ma trận P gốc (không sửa), cộng:
   - *Làm mượt* `P' = 0,85·P + 0,15·nền` để một triệu chứng bất thường không triệt tiêu bệnh.
   - *Phạt nhẹ (×0,2)* triệu chứng điển hình mà người dùng chưa nhắc — nếu không, bệnh có hồ sơ rộng (tăng huyết áp, đái tháo đường) lấn át khi chỉ kể vài triệu chứng.
   - *Tiên nghiệm phổ biến nhẹ* (×2 / ×1 / ×0,5) theo `xac_suat_nen.csv`; **là phân nhóm ước lượng, chưa phải dịch tễ**. Tắt bằng `CHATBOT_PRIOR=0`.
   - Lọc theo giới chỉ với bệnh/triệu chứng gắn rõ giới (thai kỳ, tuyến tiền liệt…). Tuổi **không** đổi điểm (giữ nguyên test cũ); tuổi chỉ dùng để thông tin và đánh giá khẩn cấp.
   - Nhiệt độ softmax 2,0 để điểm không "tự tin quá mức"; điểm là xếp hạng tương đối, không phải xác suất.
6. **Câu hỏi tiếp theo** (`bot.cau_hoi_tiep`): chọn triệu chứng có *độ giảm bất định* (information gain) lớn nhất giữa 8 bệnh đứng đầu, nhân thêm trọng số liên quan triệu chứng chính; bỏ triệu chứng mơ hồ ("da có biểu hiện bất thường"), triệu chứng không áp dụng theo giới/tuổi. Trả lời: Có / Không / Không chắc. Tối đa 5 câu.
7. **Mức độ khẩn cấp 3 bậc** (`bot.danh_gia_muc_do`): *cần cấp cứu* / *nên khám sớm* / *theo dõi tại nhà*, kèm lý do (mức nặng, khởi phát đột ngột, sốt ≥3 ngày, ho ≥3 tuần, trẻ <5 hoặc ≥65 tuổi có sốt, bệnh nền nguy cơ cao, bệnh cần loại trừ sớm trong nhóm đầu).

## Điều chưa làm được / rủi ro
- PhoBERT chưa chạy thử với trọng số thật (sandbox không có mạng); đã kiểm thử bằng mock. Chạy `pip install -r requirements-phobert.txt` rồi `python scripts/evaluate_chatbot.py` để đo lại.
- Dữ liệu P có hồ sơ bất thường (xem báo cáo). Giữ nguyên theo yêu cầu.
- Mô tả bệnh: 168/773 bệnh (nhóm phổ biến và nhóm cần loại trừ sớm), do nhóm soạn, **cần bác sĩ thẩm định**. Thông tin tuổi: 48 bệnh; các dòng thêm mới ghi nguồn "Y văn tổng quát (chưa gắn liên kết)".
- Nếu có `data_en.csv`, nên dựng lại P và thay `xac_suat_nen.csv` bằng số ca thật.

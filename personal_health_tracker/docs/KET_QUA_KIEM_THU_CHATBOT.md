# Kết quả kiểm thử chatbot

Sinh tự động bởi `python scripts/evaluate_chatbot.py --md docs/KET_QUA_KIEM_THU_CHATBOT.md`.

Trạng thái PhoBERT: đã tải = False (môi trường kiểm thử không có mô hình/mạng nên **chạy bằng từ điển + chính tả gần đúng**; PhoBERT chỉ bổ sung ứng viên triệu chứng khi có, không quyết định bệnh).

## 1. Nhận diện triệu chứng

| Bộ ca | Số ca | Precision | Recall | F1 | Phủ định đúng |
|---|---|---|---|---|---|
| Phát triển (đã dùng để sửa lỗi) | 40 | 100.0% | 100.0% | 100.0% | 9/9 |
| Mù (viết trước khi sửa) | 20 | 100.0% | 100.0% | 100.0% | 4/4 |

## 2. Xếp hạng bệnh (51 ca viết tay, nhãn = tập bệnh chấp nhận được về lâm sàng)

| Phiên bản | Top-1 | Top-3 | Top-5 |
|---|---|---|---|
| Thuật toán gốc (Bernoulli, không làm mượt) | 29.4% | 43.1% | 54.9% |
| Thuật toán cải tiến (làm mượt + phạt nhẹ triệu chứng chưa nhắc + tiên nghiệm nhẹ + lọc giới) | 49.0% | 68.6% | 78.4% |

### Ca mô phỏng từ ma trận P (4 triệu chứng/ca; tham số chọn trên seed khác seed báo cáo)

| Kịch bản | Số ca | Gốc Top-1/3/5 | Cải tiến Top-1/3/5 |
|---|---|---|---|
| Sạch | 4617 | 33.9% / 41.0% / 43.1% | 57.0% / 70.5% / 75.0% |
| Có 1 triệu chứng nhiễu/bất thường | 4622 | 1.0% / 1.8% / 2.4% | 38.0% / 56.5% / 63.0% |

### Các ca xếp hạng sai (không có bệnh chấp nhận trong Top-3)

| Câu | Triệu chứng nhận được | Top-3 của mô hình |
|---|---|---|
| Tôi bị sốt, ho, đau họng và nghẹt mũi | đau họng, ho, nghẹt mũi, sốt | Viêm kết mạc do vi khuẩn; Viêm khí quản; Viêm kết mạc |
| Tiêu chảy, nôn và đau bụng quặn | đau bụng dữ dội, đau nhói, nôn, tiêu chảy | Viêm dạ dày; Đau bụng giữa chu kỳ rụng trứng; Khó tiêu |
| Khát nước nhiều, tiểu nhiều, sụt cân, mệt mỏi | sụt cân gần đây, mệt mỏi, khát nước, đa niệu | Thiếu máu do bệnh thận mạn; Thiếu vitamin D; Bệnh thận mạn |
| Đỏ mắt, ghèn mắt, cộm mắt | dịch tiết màu trắng ở mắt, cảm giác có dị vật trong mắt, đỏ mắt | Khô mắt chưa rõ nguyên nhân; Dị vật trong mắt; Trầy xước giác mạc |
| Đau ngực, khó thở, hồi hộp | khó thở, hồi hộp, đánh trống ngực | Phình động mạch chủ bụng; Viêm màng ngoài tim; Viêm nội tâm mạc |
| Ngứa âm đạo, khí hư nhiều | ngứa âm đạo, khí hư, dịch âm đạo | Rối loạn âm hộ; Nhiễm Chlamydia; Herpes sinh dục |
| Ho kéo dài, sụt cân, ra mồ hôi đêm, ho ra máu | ho, sụt cân gần đây, ho ra máu, đổ mồ hôi | Thuyên tắc phổi; Tăng tiết mồ hôi; Bệnh Graves |
| Đau mắt cá chân và sưng sau khi bị trẹo chân | đau mắt cá chân | Viêm gân; Viêm cân gan chân; Thoái hóa khớp |
| Nổi mề đay, ngứa, nổi mẩn sau khi ăn hải sản | ngứa da, phát ban | Thủy đậu; Nhiễm nấm da; Côn trùng đốt |
| Buồn bã, chán ăn, mất ngủ, mệt mỏi, tuyệt vọng | trầm cảm, mất ngủ, chán ăn, giảm thèm ăn, mệt mỏi | Hội chứng chân không yên; Rối loạn ăn uống; Phản ứng căng thẳng cấp tính |
| Chóng mặt xoay vòng khi đổi tư thế, buồn nôn | chóng mặt, buồn nôn | Đau đầu căng cơ; Đau nửa đầu; Nôn kéo dài chưa rõ nguyên nhân |
| Trễ kinh, buồn nôn, căng tức vú | buồn nôn, đau hoặc căng tức vú, vô kinh | Vô kinh vô căn; Tình trạng sau phẫu thuật cắt vú; Nhau bong non |
| Nôn, buồn nôn, chóng mặt, đau đầu sau khi bị ngã đập đầu | chóng mặt, nôn, đau đầu, buồn nôn | Đau nửa đầu; Đau đầu sau chọc dò thắt lưng; Ngộ độc khí CO |
| Đau bụng kinh dữ dội, đau khi quan hệ | đau khi quan hệ tình dục, đau bụng kinh | Vô sinh nữ chưa rõ nguyên nhân; Bệnh lý cổ tử cung; Rối loạn âm hộ |
| Mắt nhìn mờ, đau mắt, đỏ mắt, nhìn thấy quầng sáng | giảm thị lực, đau mắt, đỏ mắt | Viêm kết mạc do virus; Khô mắt chưa rõ nguyên nhân; Viêm kết mạc dị ứng |
| Tê bì tay chân, yếu tay chân, đi lại khó | dị cảm, yếu cơ | Thuyên tắc động mạch ngoại biên; Động kinh; Viêm cột sống dính khớp |

## 3. Dấu hiệu nguy hiểm

| Bộ ca | Độ nhạy cấp cứu | Độ nhạy 'khám sớm' | Đúng khi không nguy hiểm | Báo động giả | Bỏ sót cấp cứu |
|---|---|---|---|---|---|
| Phát triển (46) | 100.0% | 100.0% | 100.0% | 0 | 0 |
| Mù (20) | 100.0% | 100.0% | 100.0% | 0 | 0 |

## 4. Giới hạn cần biết

- Nhãn do nhóm tự viết, quy mô nhỏ (51 ca xếp hạng); đây là kiểm thử hồi quy, **không phải thẩm định lâm sàng**.
- Bộ ca mù chỉ mù ở lần đo đầu; sau khi sửa lỗi nó không còn mù hoàn toàn. Cần bộ ca mới do bác sĩ viết để đánh giá độc lập.
- Ma trận P (dữ liệu gốc, giữ nguyên) có hồ sơ bất thường: ví dụ 'viêm kết mạc do vi khuẩn' có ho 0,74 và đau họng 0,73. Điều này kéo thứ hạng của một số ca hô hấp; sửa cần dữ liệu huấn luyện tốt hơn, không phải sửa thuật toán.
- Tiên nghiệm phổ biến là phân nhóm ước lượng (xem `xac_suat_nen.csv`), chưa phải số liệu dịch tễ Việt Nam.
- Ca mô phỏng lấy mẫu từ chính P nên chỉ so sánh tương đối giữa các biến thể thuật toán.

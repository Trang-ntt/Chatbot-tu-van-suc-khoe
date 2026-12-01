# Đối chiếu 7 yêu cầu nâng cấp chatbot y tế

| # | Yêu cầu | Cách triển khai | Kiểm chứng / giới hạn |
|---|---|---|---|
| 1 | Bản dịch y khoa | Dùng từ điển 773 bệnh + 377 triệu chứng; chuẩn hóa 224 nhãn triệu chứng và 23 nhãn bệnh có thuật ngữ/dịch chưa phù hợp; giữ tên riêng y khoa và chữ viết tắt chuẩn khi cần. | Test khóa từ điển khớp toàn bộ nhãn mô hình, không rỗng/không để nguyên nhãn tiếng Anh; CI chạy `scripts/audit_translations.py`. Tên riêng y khoa và chữ viết tắt chuẩn như Parkinson, Turner, COPD, HIV được giữ khi cần thiết. |
| 2 | Nhận diện tiếng Việt tự nhiên | Bộ trích xuất lai: khớp từ điển/biến thể trước, tùy chọn PhoBERT-SimCSE để so khớp ngữ nghĩa câu với triệu chứng. | NLP chỉ trả mã triệu chứng; Naive Bayes mới xếp hạng bệnh. Cần cài `requirements-phobert.txt`; nếu thiếu mô hình thì dùng từ điển. Chưa tuyên bố chất lượng NLP lâm sàng nếu chưa có bộ câu tiếng Việt gán nhãn. |
| 3 | So sánh thuật toán | Giữ Naive Bayes gốc; so sánh Bernoulli NB và Multinomial NB trên cùng phép chia train/test và cùng mẫu hold-out. | Kết quả chi tiết ở `ALGORITHM_BENCHMARK.md`; mô hình gốc tốt nhất trên lần chạy hiện tại nên được giữ. |
| 4 | Tuổi, giới và yếu tố liên quan | Tuổi/giới được hiển thị như thông tin tham khảo; chỉ dùng điều kiện giới khi bảng nguồn có chỉ định (ví dụ bệnh tuyến tiền liệt). | Ma trận triệu chứng–bệnh không có AGE/SEX, vì vậy không tự thêm hệ số vào điểm. Không dùng tuổi để loại trừ bệnh. |
| 5 | Câu hỏi tiếp theo | Chọn triệu chứng có phương sai/tính phân biệt cao nhất giữa 6 bệnh đang đứng đầu; tránh hỏi lại triệu chứng đã xác nhận/phủ nhận. | API trả lý do chọn câu hỏi và các nhóm bệnh có mức xuất hiện khác nhau trong dữ liệu. |
| 6 | Cảnh báo nguy hiểm | Kiểm tra dấu hiệu cấp cứu trước khi xử lý câu trả lời có/không và trước khi tiếp tục hỏi. | Test trường hợp người dùng đang ở câu hỏi tiếp theo nhưng trả lời kèm khó thở dữ dội. Cảnh báo cấp cứu tách khỏi dấu hiệu cần đánh giá sớm. |
| 7 | Giải thích kết quả | Hiển thị triệu chứng xác nhận/phủ nhận và triệu chứng nào góp phần hỗ trợ từng bệnh theo tần suất trong ma trận huấn luyện. | Nêu rõ tần suất có điều kiện không phải xác suất mắc bệnh và không chứng minh quan hệ nhân quả. |

## Bổ sung sau rà soát trải nghiệm hội thoại

- Chatbot tiếp nhận chào hỏi và câu hỏi tự nhiên, không yêu cầu người dùng chỉ nhập tên triệu chứng.
- Người dùng có thể hỏi lời khuyên sau khi kể triệu chứng; câu hỏi này không được hiểu nhầm thành câu trả lời "không" cho câu hỏi phân biệt.
- Trợ lý cá nhân dùng tuổi và chỉ số đã lưu để trình bày bối cảnh, xu hướng và ngưỡng cá nhân; không dùng chúng để xếp hạng bệnh khi dữ liệu huấn luyện không có các biến đó.
- Giới tính có thể để trống; không suy đoán giới tính.
- Lịch sử phiên cá nhân phải lọc theo chủ sở hữu.

## Quy tắc an toàn

Chatbot không chẩn đoán, không kê đơn, không đề xuất liều thuốc. Khi có dấu hiệu cấp cứu, dừng hỏi và khuyến nghị gọi cấp cứu/đến cơ sở y tế ngay. Không dùng điểm phù hợp để trì hoãn chăm sóc y tế.

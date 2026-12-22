# Kế hoạch kiểm thử

Chỉ dùng dữ liệu giả lập. Chạy tại thư mục dự án: `pytest -q`. Chạy thêm kiểm tra bản dịch: `python scripts/audit_translations.py`.

| ID | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| T01 | Đăng nhập hợp lệ | JWT và vai trò |
| T02 | Sai mật khẩu | HTTP 401 |
| T03 | Username trùng | HTTP 409 |
| T04 | User đọc hồ sơ của mình | Thành công |
| T05 | Viewer gọi API user-only | HTTP 403 |
| T06 | Huyết áp thiếu tâm trương | HTTP 400 |
| T07 | Ghi số đo | Lưu đúng chủ sở hữu |
| T08 | Vượt ngưỡng đã cài | Sinh cảnh báo |
| T09 | CSV lỗi | Bỏ qua dòng không hợp lệ |
| T10 | Chuỗi dữ liệu tăng/giảm | Phân loại xu hướng |
| T11 | Viewer chưa được cấp quyền | HTTP 403 |
| T12 | User đồng ý chia sẻ | Viewer đọc được số đo |
| T13 | User thu hồi chia sẻ | Viewer bị HTTP 403 |
| T14 | User A đọc dữ liệu User B | Không truy cập được |
| T15 | Xuất Excel | Tải được tệp |
| T16 | Khách phân tích triệu chứng | Không cần đăng nhập, không đọc hồ sơ |
| T17 | Trợ lý cá nhân | Chỉ đọc số đo của user trong JWT |
| T18 | Khách gọi trợ lý cá nhân | HTTP 401 |
| T19 | PhoBERT/NLP | NLP chỉ trả mã triệu chứng; fallback từ điển khi thiếu model |
| T20 | Từ điển y khoa | 773 bệnh + 377 triệu chứng, không rỗng/không để nguyên nhãn tiếng Anh |
| T21 | Câu hỏi tiếp theo | Chọn triệu chứng chưa hỏi có độ phân biệt giữa nhóm bệnh đầu |
| T22 | Cấp cứu trong lúc đang chờ trả lời có/không | Dừng hỏi và cảnh báo ngay |
| T23 | Phủ định dấu hiệu nguy hiểm | Không cảnh báo nhầm |
| T24 | Ngạt mũi, sốt, ho | Không bị hiểu nhầm thành ngất/cấp cứu |
| T25 | Giải thích bệnh | Có triệu chứng đã xác nhận và tần suất trong dữ liệu |
| T26 | Tuổi/giới | Không có hệ số tự đặt; chỉ hiển thị thông tin nguồn hỗ trợ |
| T27 | Lịch thuốc | Tạo, nhắc, ghi nhận đã uống, xem lịch sử, cách ly theo user |
| T28 | Lịch khám | Lưu bác sĩ/địa điểm/nhắc trước, chỉ user sở hữu đọc được |
| T29 | Menu một trang | Chuyển khu vực mượt, không mở tab mới |
| T30 | JS và ASGI | Node syntax check và import ứng dụng thành công |
| T31 | Chat tự nhiên | Chào hỏi và hỏi chức năng không bị trả về lỗi chưa nhận diện triệu chứng |
| T32 | Tư vấn sau triệu chứng | Có gợi ý chăm sóc hỗ trợ theo triệu chứng và nhóm tuổi; không kê đơn |
| T33 | Giới tính không khai báo | Khách và tài khoản cá nhân vẫn mở được chatbot nếu đã có ngày sinh |
| T34 | Lịch sử hội thoại | Phiên cá nhân được lưu/khôi phục và không đọc chéo giữa hai user |
| T35 | Chỉ số sức khỏe | API nói rõ chỉ số không phải biến của mô hình bệnh; chỉ dùng xu hướng/ngưỡng cá nhân |
| T36 | Giao diện chatbot | Bố cục hai cột, gửi bằng Enter, khôi phục phiên và không có lỗi JavaScript |

Kiểm thử bảo mật: token sai/hết hạn phải bị từ chối; mọi truy vấn riêng tư lọc theo ID lấy từ JWT; viewer cần consent còn hiệu lực; admin không mặc nhiên được xem số đo riêng tư.

Lưu ý: kiểm thử PhoBERT thực tế cần cài `requirements-phobert.txt` và tải trọng số. Bộ kiểm thử CI dùng mock/fallback để không tải mô hình 135M tham số trên mỗi lần chạy; chất lượng trích xuất cần được đánh giá thêm bằng tập câu tiếng Việt có gán nhãn.


## Phân tích chỉ số sức khỏe

| ID | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| A01 | Đổi đường huyết mg/dL sang mmol/L | Chia cho 18; đơn vị mmol/L giữ nguyên |
| A02 | Gộp số đo theo ngày/tháng | Nhãn thời gian và trung bình đúng |
| A03 | Gộp huyết áp | Giữ riêng trung bình tâm thu và tâm trương |
| A04 | Dữ liệu nhập không theo thứ tự thời gian | Sắp xếp theo measured_at trước khi phân tích |
| A05 | Kỳ gộp không hợp lệ | Báo ValueError |
| A06 | Xu hướng có ít hơn 3 lần đo | Không kết luận xu hướng |
| A07 | Kết quả phân tích | Có cảnh báo rằng thống kê không phải chẩn đoán |


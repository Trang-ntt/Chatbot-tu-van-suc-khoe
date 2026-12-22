# Ghi chú kiểm thử và giới hạn hiện tại

Tài liệu này mô tả đúng phạm vi của ứng dụng tích hợp trong nhánh `main`. Các thư mục mã nguồn cũ ở cấp gốc (ví dụ `routers/`, `services/`, `templates/`, `static/`, `auth.py`, `database.py`) là tài liệu/bản thử nghiệm lịch sử; website chính hiện chạy từ `main.py` và `personal_health_tracker/app/`.

## Đã có trong ứng dụng tích hợp

- Đăng ký, đăng nhập và phân quyền admin / user / viewer.
- Hồ sơ, số đo, xu hướng, ngưỡng cảnh báo, nhắc đo/vận động, báo cáo Excel/PDF.
- Chatbot khách và chatbot cá nhân; lịch sử cá nhân được phân tách theo tài khoản.
- Danh mục thuốc, lịch nhắc, ghi nhận đã uống; yêu cầu khám mô phỏng.
- Chia sẻ dữ liệu theo sự đồng ý và thu hồi quyền chia sẻ.
- Kiểm thử API, bảo mật, dịch thuật, JavaScript và điều hướng trình duyệt trong GitHub Actions.

## Giới hạn cần công khai với người dùng

1. Nhắc thuốc/lịch khám là thông báo của trình duyệt, chỉ hoạt động khi website đang mở và đã cấp quyền thông báo; chưa có dịch vụ gửi nền/email/SMS.
2. Yêu cầu khám chỉ được lưu trong ứng dụng, không gửi tới bệnh viện và không phải lịch hẹn đã xác nhận.
3. PhoBERT-SimCSE là tùy chọn; CI kiểm tra fallback/mô phỏng NLP, không tải trọng số mô hình lớn. Cần đánh giá riêng chất lượng trên tập câu tiếng Việt có gán nhãn trước khi triển khai thực tế.
4. Mô hình bệnh chỉ xếp hạng theo dữ liệu triệu chứng; điểm phù hợp không phải xác suất mắc bệnh. Tuổi/giới không được tự ý cộng trọng số.
5. SQLite mặc định phù hợp chạy đồ án/local. Khi triển khai nhiều người dùng cần cấu hình lưu trữ bền vững, sao lưu và bảo vệ dữ liệu.
6. Ứng dụng là công cụ đồ án hỗ trợ theo dõi, không phải thiết bị y tế, không chẩn đoán và không kê đơn.

## Kiểm thử bổ sung trước khi bàn giao

- Chạy theo hướng dẫn trong README ở môi trường Windows 11 sạch.
- Kiểm tra thủ công thông báo trình duyệt trên trình duyệt và thiết bị đích.
- Kiểm tra sao lưu/khôi phục SQLite và triển khai có ổ đĩa bền vững nếu dùng máy chủ.

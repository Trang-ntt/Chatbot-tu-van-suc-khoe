# Ghi chú kiểm thử và giới hạn hiện tại

Nhánh này sử dụng cấu trúc mã nguồn đang có ở thư mục gốc: `main.py`, `auth.py`, `database.py`, `routers/`, `services/`, `static/`. Không còn phụ thuộc vào thư mục `personal_health_tracker/`.

## Chức năng tài khoản và báo cáo

- Đăng ký, đăng nhập, xem hồ sơ và đăng xuất phía trình duyệt.
- Cập nhật hồ sơ, đổi mật khẩu, xóa tài khoản có xác nhận mật khẩu.
- Vai trò admin / user / viewer; viewer chỉ đọc.
- Chủ sở hữu cấp và thu hồi quyền xem dữ liệu cho tài khoản viewer.
- Admin quản lý tài khoản nhưng không có API đọc hồ sơ sức khỏe riêng tư.
- Xuất báo cáo Excel chi tiết và PDF tổng quan, giới hạn dữ liệu theo tài khoản đang đăng nhập.

## Giới hạn cần công khai với người dùng

1. Đăng xuất hiện xóa token ở phía trình duyệt; JWT stateless chưa có blacklist thu hồi token phía máy chủ.
2. PDF là báo cáo tổng quan số lượng dữ liệu; Excel chứa các bảng chi tiết.
3. Quyền chia sẻ hiện áp dụng cho các nhóm dữ liệu triệu chứng, phân tích triệu chứng, thuốc và lịch tái khám; không tự động chia sẻ mọi thông tin tài khoản.
4. Nhắc thuốc/lịch khám là thông báo của trình duyệt, chỉ hoạt động khi website đang mở và đã cấp quyền thông báo; chưa có dịch vụ gửi nền/email/SMS.
5. Yêu cầu khám chỉ được lưu trong ứng dụng, không gửi tới bệnh viện và không phải lịch hẹn đã xác nhận.
6. SQLite phù hợp chạy đồ án/local; triển khai thật cần lưu trữ bền vững, sao lưu và bảo vệ dữ liệu.
7. Ứng dụng là công cụ đồ án hỗ trợ theo dõi, không phải thiết bị y tế, không chẩn đoán và không kê đơn.

## Chạy và kiểm thử

```powershell
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
python -m pytest -q
```

Mở Swagger tại `http://127.0.0.1:8000/docs`. Có thể cấu hình `DATABASE_PATH` và bắt buộc đặt `JWT_SECRET` riêng khi triển khai.

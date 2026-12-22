# Mô hình dữ liệu

```mermaid
erDiagram
 USERS ||--o| PROFILES : owns
 USERS ||--o{ METRICS : records
 USERS ||--o{ THRESHOLDS : configures
 USERS ||--o{ ALERTS : receives
 USERS ||--o{ REMINDERS : schedules
 USERS ||--o{ APPOINTMENTS : books
 USERS ||--o{ SHARES : grants
 USERS ||--o{ SHARES : receives
```

- `users`: tài khoản và vai trò admin/user/viewer.
- `profiles`: hồ sơ 1-1 với user.
- `metrics`: số đo theo thời gian; huyết áp dùng `value` = tâm thu và `secondary_value` = tâm trương.
- `thresholds`: ngưỡng theo user + loại chỉ số, lưu tên nguồn, URL và bối cảnh.
- `alerts`: lịch sử cảnh báo theo số đo.
- `reminders`: lịch nhắc đo, thuốc, vận động.
- `shares`: quan hệ chủ dữ liệu → viewer, có thời điểm đồng ý và thu hồi.

Mọi truy vấn riêng tư phải ràng buộc user id lấy từ JWT. Viewer chỉ đọc dữ liệu khi có share đang hoạt động; admin không tự động được đọc dữ liệu sức khỏe.

## Lịch khám (`appointments`)

- `id`: mã yêu cầu đặt lịch.
- `user_id`: tài khoản sở hữu lịch; luôn lấy từ JWT, không nhận từ dữ liệu client.
- `specialty`: chuyên khoa; `doctor_name` hoặc `location`: bác sĩ/cơ sở mong muốn (ít nhất một trường phải có).
- `preferred_at`: ngày giờ khám theo ISO 8601 có múi giờ; API chuẩn hóa thời điểm về UTC.
- `reason`, `note`: lý do khám và ghi chú.
- `remind_before_minutes`: số phút nhắc trước giờ khám; giá trị 0 nghĩa là không nhắc.
- `status`: `pending` hoặc `cancelled`; chỉ yêu cầu `pending` mới được nhắc và hủy.
- `created_at`: thời điểm tạo yêu cầu.

Chỉ chủ tài khoản có vai trò `user` được tạo, xem, nhận dữ liệu nhắc và hủy lịch của mình. User khác không thể đọc/hủy lịch; viewer và admin không được dùng API lịch khám cá nhân. Thông báo trình duyệt được kiểm tra khi trang đang mở và người dùng đã cấp quyền; yêu cầu đặt lịch mô phỏng không đồng nghĩa cơ sở y tế đã xác nhận lịch hẹn.

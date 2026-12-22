# Mô hình dữ liệu

```mermaid
erDiagram
 USERS ||--o| PROFILES : owns
 USERS ||--o{ METRICS : records
 USERS ||--o{ THRESHOLDS : configures
 USERS ||--o{ ALERTS : receives
 USERS ||--o{ REMINDERS : schedules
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


## Hợp đồng dữ liệu cho phân tích xu hướng

Các hàm trong `app/analytics.py` nhận bản ghi theo cấu trúc của bảng `metrics`:
`metric`, `value`, `secondary_value`, `unit`, `measured_at`.
Với huyết áp, `value` là tâm thu và `secondary_value` là tâm trương.
Dữ liệu được sắp xếp theo `measured_at` trước khi tính xu hướng hoặc gộp theo ngày/tuần/tháng.
Không tự chuyển đổi hoặc so sánh các giá trị có đơn vị khác nhau, ngoại trừ hàm chuyển đổi đường huyết `to_mmol` khi bên gọi xác định đúng đơn vị.

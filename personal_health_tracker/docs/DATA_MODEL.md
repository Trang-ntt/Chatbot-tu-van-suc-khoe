# Mô hình dữ liệu

```mermaid
erDiagram
 USERS ||--o| PROFILES : owns
 USERS ||--o{ METRICS : records
 USERS ||--o{ THRESHOLDS : configures
 USERS ||--o{ ALERTS : receives
 USERS ||--o{ REMINDERS : schedules
 USERS ||--o{ MEDICATIONS : owns
 MEDICATIONS ||--o{ MEDICATION_LOGS : records
 USERS ||--o{ MEDICATION_LOGS : records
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
- `medications`: thuốc thuộc một tài khoản; lưu tên, liều dùng, hướng dẫn, giờ uống, ngày bắt đầu/kết thúc, chu kỳ và trạng thái kích hoạt.
- `medication_logs`: lịch sử theo từng tài khoản và thuốc; lưu trạng thái `taken`, `not_taken`, `missed`, giờ lịch dự kiến và thời điểm ghi nhận. Chỉ mục duy nhất ngăn ghi trùng cùng một lần uống.

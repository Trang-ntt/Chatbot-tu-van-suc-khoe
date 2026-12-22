# Báo cáo kiểm thử

Cập nhật: 23/12/2026

## Phạm vi và môi trường

- Python 3.11; dependencies lấy từ `personal_health_tracker/requirements.txt`.
- Chỉ sử dụng dữ liệu giả lập trong kiểm thử tự động.
- CI kiểm tra cú pháp, nhãn tiếng Việt, pytest và import ứng dụng từ repository root.
- Docker CI build image, khởi chạy container và gọi endpoint `/api/health`.
- Kết quả thực tế của lần chạy mới nhất được theo dõi tại tab Actions: https://github.com/Trang-ntt/Chatbot-tu-van-suc-khoe/actions

## Kết quả đã xác nhận

- Workflow trên `main` trước thay đổi tài liệu: job `tests` và `docker-build` đều thành công (run 51188852908).
- PR #47 trước đó đã build Docker thành công và chạy pytest, clean install/import thành công (run 51188475256).
- Ứng dụng hiện nhúng DejaVu Sans trong PDF khi font tồn tại ở image Docker; Dockerfile cài `fonts-dejavu-core`.
- APScheduler tạo alert lưu trong SQLite khi tiến trình ứng dụng đang chạy. Đây là thông báo trong ứng dụng, không phải push/email/SMS khi trình duyệt đóng.

## Kiểm thử được bổ sung trong thay đổi này

- `tests/test_backup_db.py`: tạo SQLite tạm, chèn hai bản ghi giả lập, sao lưu, khôi phục sang file mới, rồi xác nhận `PRAGMA integrity_check` và dữ liệu.
- Workflow Docker runtime: build image, chạy container và chờ `GET /api/health` trả HTTP thành công.
- Chỉ đánh dấu hai kiểm thử bổ sung là đạt sau khi GitHub Actions của nhánh/PR chạy xanh; không suy diễn kết quả trước khi workflow hoàn tất.

## Chưa được xác nhận trong môi trường này

- Chưa thực hiện thao tác trực tiếp trên máy Windows của người dùng. Docker CI là kiểm thử container trên runner GitHub, không chứng minh Docker Desktop trên máy cá nhân đã được cài/cấu hình.
- Chưa thực hiện kiểm thử giao diện Chromium mới trong lần cập nhật này.
- Chưa kiểm thử khôi phục từ cơ sở dữ liệu cá nhân; chỉ dùng file SQLite tạm và dữ liệu giả lập.
- Chưa xác nhận thông báo nhắc lịch khi máy chủ dừng. Scheduler chạy trong vòng đời tiến trình server; browser notification chỉ hoạt động khi trang mở và được cấp quyền.
- Không kiểm thử gửi email/SMS/push vì ứng dụng hiện không cung cấp các kênh đó.

## Các điểm cần lưu ý

- Không dùng dữ liệu sức khỏe thật trong demo/CI.
- Sao lưu trước khi nâng cấp schema hoặc thay đổi dữ liệu. Khi khôi phục, dừng ứng dụng trước và kiểm tra file đích.
- SQLite chỉ bền vững nếu file nằm trên ổ đĩa không bị xóa. Cấu hình Render hiện dùng `/tmp/health_tracker.db` và không thuộc phạm vi triển khai ở giai đoạn này.
- Kết quả chatbot/analytics chỉ phục vụ thông tin và kiểm thử phần mềm, không phải chẩn đoán y khoa.

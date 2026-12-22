# User Flow và phân quyền

## Luồng người dùng
1. Đăng ký/đăng nhập → nhận JWT.
2. Cập nhật hồ sơ cá nhân.
3. Ghi chỉ số hoặc nhập CSV → kiểm tra dữ liệu → lưu SQLite.
4. Hệ thống so ngưỡng do chính người dùng cấu hình và kiểm tra thay đổi đột ngột → tạo cảnh báo.
5. Chọn loại chỉ số/khoảng thời gian → trung bình trượt, hồi quy tuyến tính, Z-score → hiển thị xu hướng tham khảo.
6. Tạo nhắc đo/thuốc/vận động.
7. Tự nguyện chia sẻ cho tài khoản viewer → lưu consent; có thể thu hồi.
8. Xuất báo cáo Excel/PDF.

## Ma trận quyền
| Chức năng | Admin | User | Viewer |
|---|---:|---:|---:|
| Xem danh sách tài khoản | Có | Không | Không |
| Sửa hồ sơ cá nhân | Không | Của mình | Không |
| Nhập/xóa số đo | Không | Của mình | Không |
| Cấu hình ngưỡng/nhắc nhở | Không | Của mình | Không |
| Đọc số đo được chia sẻ | Không mặc định | Của mình | Có consent còn hiệu lực |
| Thu hồi chia sẻ | Không | Của mình | Không |

Viewer không có quyền tự cấp quyền cho mình. Chủ dữ liệu là người quyết định chia sẻ và thu hồi.

## Luồng đặt lịch và nhắc tái khám

1. Người dùng đăng nhập bằng tài khoản có vai trò `user`.
2. Mở mục **Đặt lịch khám**, chọn chuyên khoa, nhập ít nhất tên bác sĩ hoặc cơ sở khám mong muốn.
3. Chọn ngày giờ trong tương lai, nhập lý do khám và ghi chú tùy chọn.
4. Chọn khoảng nhắc trước giờ khám (0, 15, 30, 60 phút hoặc 1 ngày) rồi gửi yêu cầu.
5. API lưu yêu cầu ở trạng thái `pending`, gắn `user_id` từ JWT và chuẩn hóa ngày giờ về UTC.
6. Khi trang web đang mở và người dùng đã cấp quyền thông báo trình duyệt, ứng dụng kiểm tra lịch đến hạn mỗi phút và hiển thị nhắc lịch.
7. Người dùng xem danh sách lịch của mình; có thể hủy yêu cầu đang chờ. Lịch đã hủy không còn được nhắc.

Lưu ý: đây là chức năng lưu yêu cầu mô phỏng, không kết nối hệ thống đặt lịch của bệnh viện/phòng khám và không xác nhận chỗ khám. Thông báo trên trình duyệt không chạy nền khi đóng trang.

## Quyền truy cập lịch khám

| Hành động | Admin | User | Viewer |
|---|---:|---:|---:|
| Tạo yêu cầu khám | Không | Của mình | Không |
| Xem danh sách lịch khám | Không | Của mình | Không |
| Nhận dữ liệu lịch cần nhắc | Không | Của mình | Không |
| Hủy yêu cầu đang chờ | Không | Của mình | Không |
| Truy cập lịch của user khác | Không | Không | Không |

Mọi API lịch khám dùng xác thực JWT và dependency `only_user`; truy vấn SQL luôn lọc theo `user_id` lấy từ token. Không tin `user_id` do trình duyệt gửi lên.

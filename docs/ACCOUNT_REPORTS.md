# Tài khoản, phân quyền, chia sẻ dữ liệu và báo cáo

## Phạm vi

- Đăng ký, đăng nhập, xem thông tin tài khoản và đăng xuất phía trình duyệt.
- Cập nhật hồ sơ, đổi mật khẩu và xóa tài khoản.
- Ba vai trò: `admin`, `user`, `viewer`.
- Viewer chỉ có quyền GET; không thể tạo/sửa/xóa dữ liệu.
- Người sở hữu dữ liệu chủ động cấp quyền cho tài khoản có vai trò viewer bằng email.
- Chủ sở hữu có thể thu hồi quyền; sau khi thu hồi, API dữ liệu chia sẻ trả về HTTP 403.
- Quản trị viên quản lý tài khoản nhưng không có API đọc hồ sơ sức khỏe riêng tư.
- Báo cáo Excel đầy đủ và PDF tổng quan chỉ xuất dữ liệu của tài khoản đang đăng nhập.

## API

| Phương thức | Endpoint | Mục đích |
|---|---|---|
| POST | /api/register | Đăng ký |
| POST | /api/login | Đăng nhập |
| GET | /api/me | Thông tin tài khoản |
| POST | /api/logout | Hướng dẫn xóa token ở trình duyệt |
| PATCH | /api/account/me | Cập nhật họ tên, số điện thoại |
| PATCH | /api/account/password | Đổi mật khẩu |
| DELETE | /api/account/me | Xóa tài khoản sau khi xác nhận mật khẩu |
| GET | /api/admin/users | Quản lý thông tin tài khoản |
| PATCH | /api/admin/users/{user_id} | Đổi vai trò/khóa tài khoản |
| POST | /api/shares | Cấp quyền cho viewer |
| GET | /api/shares/outgoing | Danh sách đã chia sẻ |
| GET | /api/shares/incoming | Danh sách được chia sẻ |
| DELETE | /api/shares/{share_id} | Thu hồi quyền |
| GET | /api/shares/data/{owner_id} | Xem dữ liệu được chia sẻ |
| GET | /api/export/mine | Tải Excel |
| GET | /api/export/mine/pdf | Tải PDF |

## Quy tắc bảo mật

1. Mỗi request xác thực lại tài khoản và vai trò từ database; không tin role nằm trong JWT.
2. Tất cả truy vấn dữ liệu cá nhân phải lọc theo UserId của chủ sở hữu.
3. Viewer chỉ đọc và chỉ được xem dữ liệu khi có bản ghi DataShares đang hiệu lực.
4. Admin không có quyền vượt qua kiểm tra chia sẻ và không có endpoint đọc hồ sơ sức khỏe của người dùng.
5. Mật khẩu được băm bằng bcrypt; API không trả PasswordHash.
6. JWT hiện là stateless, thời hạn 8 giờ. Đăng xuất phía client phải xóa access_token; chưa có blacklist token phía máy chủ.

## Chạy và kiểm thử

```powershell
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
python -m pytest -q
```

Mở Swagger tại `http://127.0.0.1:8000/docs`.

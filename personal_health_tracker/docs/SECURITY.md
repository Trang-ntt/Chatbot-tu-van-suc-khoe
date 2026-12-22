# Bảo mật (bản demo)

## Đang có
- Mật khẩu băm bằng bcrypt; JWT có thời hạn, đổi mật khẩu làm token cũ hết hiệu lực.
- Dữ liệu được lọc theo chủ sở hữu; người xem chỉ đọc phần được chia sẻ, còn hạn.
- Production từ chối JWT secret mẫu; không tự tạo tài khoản demo.
- Chặn đăng nhập sai quá 10 lần trong 5 phút (trong bộ nhớ một tiến trình).
- Giao diện escape dữ liệu người dùng; file Excel chống chèn công thức.

## Chưa có, cần làm trước khi dùng dữ liệu thật
- Xác minh email, khôi phục mật khẩu, xác thực hai bước.
- Giới hạn request cho toàn bộ API; nhật ký kiểm toán.
- Mã hóa database, sao lưu tự động, đánh giá pháp lý về dữ liệu sức khỏe.

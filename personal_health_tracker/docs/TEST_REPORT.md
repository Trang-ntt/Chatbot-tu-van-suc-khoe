# Kết quả kiểm thử (23/12/2026)

- pytest trên Python 3.11, cài từ `requirements.txt` ở thư mục gốc: xem kết quả GitHub Actions của commit tương ứng.
- Đã thử trên Chromium: chỉnh sửa dữ liệu, biểu đồ, xuất Excel/PDF, màn hình người xem, bố cục rộng 390px.
- Chatbot: 6 câu mô tả tình huống nguy hiểm đều trả cảnh báo cấp cứu. Đây không phải đánh giá y khoa.

## Tồn tại đã biết
- PDF dùng font Helvetica nên chữ tiếng Việt có dấu (ví dụ trong đơn vị đo) có thể hiển thị sai.
- Ứng dụng không gửi email; email chỉ được lưu trong tài khoản.
- Nhắc lịch chỉ hoạt động khi ứng dụng đang mở trên trình duyệt.
- Cấu hình Render lưu SQLite ở `/tmp`, dữ liệu mất khi khởi động lại.
- Dockerfile chưa được build thử.

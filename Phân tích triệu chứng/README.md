# Nhánh phân tích triệu chứng, chỉ số sức khỏe, cảnh báo và xu hướng

## Chạy
Mở `app/static/index.html` bằng Chrome hoặc Edge (bấm đúp, hoặc Live Server trong VS Code). Không cần cài gì.
Có mạng thì hiện ảnh đầu trang và font Be Vietnam Pro; không có mạng vẫn dùng được.

Xem nhanh xu hướng: mục "Nhập chỉ số" → "Nạp dữ liệu giả lập", rồi mở mục "Xu hướng".

## Kiểm thử (từ thư mục personal_health_tracker)
    pip install -r requirements-dev.txt
    pytest -q tests
    playwright install chromium
    python scripts/browser_smoke.py

## Ghép với bài của nhóm
- KHÔNG chép đè thẳng lên `app/static/index.html` của nhóm vì sẽ mất các phần của bạn khác.
  Ghép các mục, các file .js và phần CSS vào trang chung.
- Thanh bên của trang này chỉ có các mục của nhánh; nhóm gộp vào thanh bên chung.
- Dữ liệu đang lưu trong trình duyệt (localStorage). Ô "Tài khoản" chỉ tách dữ liệu, không phải đăng nhập.
  Đăng nhập, phân quyền, chia sẻ, nhắc nhở, xuất Excel/PDF thuộc phần khác của nhóm.
- `app/analytics.py` có thể import vào backend FastAPI (chỉ dùng thư viện chuẩn).

## Sinh lại dữ liệu chatbot
Đặt `mo_hinh.npz`, `dong_nghia.csv`, `phan_loai_do_tuoi.csv` vào `data/` (đã có `tu_dien.csv`), cài numpy, chạy
`python scripts/xuat_du_lieu_web.py`.

## Phần do AI hỗ trợ
Claude (Anthropic) hỗ trợ viết và sửa mã xử lý chỉ số, giao diện, kiểm thử, tài liệu và sửa một số tên triệu chứng.
Phân tích xu hướng trong ứng dụng dùng công thức thống kê (trung bình trượt, hồi quy tuyến tính, Z-score), không gọi mô hình AI bên ngoài.
Phân tích triệu chứng dùng ma trận xác suất có sẵn của chatbot; hãy ghi thêm nguồn bộ dữ liệu của nhóm vào báo cáo.

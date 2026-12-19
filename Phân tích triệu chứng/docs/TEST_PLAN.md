# Kế hoạch kiểm thử

## Tự động: `pytest -q tests`
| Nội dung | Kết quả mong đợi |
|---|---|
| mmol/L và mg/dL cùng giá trị | Không báo thay đổi đột ngột |
| Nhập bổ sung ngày cũ | So với lần đo trước theo thời gian đo |
| Đường huyết khác bối cảnh | Không so sánh với nhau |
| Vượt ngưỡng, nguy hiểm | Đúng mã cảnh báo |
| Gộp ngày/tuần/tháng, trung bình trượt, hồi quy | Đúng số |
| Dữ liệu mẫu | Phát hiện điểm 8,9 bất thường |
| JavaScript và Python | Cùng kết quả (cần Node.js) |

## Giao diện: `python scripts/browser_smoke.py`
Phân tích triệu chứng; thêm, sửa, xóa chỉ số; cảnh báo nguy hiểm; chặn mã HTML trong ghi chú;
nhập CSV, không nhập trùng, xuất CSV; biểu đồ 5 chỉ số theo ngày/tuần/tháng; đổi đơn vị ngưỡng;
mục tiêu; thêm loại chỉ số; không tràn ngang ở máy tính và điện thoại; không lỗi JavaScript.

## Chưa kiểm thử tự động
Firefox, Safari; độ chính xác y khoa của mô hình phân tích triệu chứng.

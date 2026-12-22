# Nhắc uống thuốc

Ứng dụng web front-end dùng HTML, CSS và JavaScript thuần.

## Chạy trên máy

1. Mở thư mục dự án bằng Visual Studio Code.
2. Cài extension **Live Server** (nếu chưa có).
3. Nhấn chuột phải `index.html` → **Open with Live Server**.
4. Mở bằng `http://127.0.0.1:5500` hoặc địa chỉ localhost do Live Server cung cấp.

Có thể mở trực tiếp `index.html`, nhưng camera thường chỉ hoạt động trong ngữ cảnh bảo mật như `localhost` hoặc HTTPS.

## Các chức năng cần kiểm thử

- **Thử chuông:** nhấn biểu tượng chuông ở góc trên; trình duyệt cần được phép phát âm thanh.
- **Mở camera:** nhấn “Mở Camera”, cấp quyền truy cập camera.
- **Chụp ảnh và OCR:** đợi video hiện hình, nhấn “Chụp & Quét đa mục”; Tesseract.js được tải từ CDN nên cần Internet.
- **Tra cứu thuốc:** nhập tên/hoạt chất. Ứng dụng hiển thị danh mục mẫu offline và thử truy vấn nhãn thuốc từ openFDA khi có Internet.
- **Thêm thuốc vào lịch:** chọn “Chọn thêm vào lịch” hoặc nhập thủ công.

## Lưu ý dữ liệu

Danh mục thuốc trong `script.js` hiện có 50 dữ liệu thuốc mẫu để trình diễn chức năng tìm kiếm. Mô tả chỉ mang tính tham khảo, không phải tư vấn điều trị; không dùng để tự kê đơn, thay đổi liều hoặc thay thế thông tin từ bác sĩ/dược sĩ. API openFDA là nguồn nhãn thuốc Hoa Kỳ, không phải cơ sở dữ liệu thuốc Việt Nam.

## Đưa dự án lên GitHub bằng VS Code

1. Mở thư mục `nhac-uong-thuoc` trong VS Code.
2. Chọn biểu tượng **Source Control** ở thanh bên trái.
3. Chọn **Initialize Repository** nếu thư mục chưa có Git.
4. Kiểm tra danh sách thay đổi; nhập nội dung commit, ví dụ `Update medicine catalogue and camera/alarm tests`.
5. Chọn **Commit** (xác nhận Stage All nếu VS Code hỏi).
6. Chọn **Publish Branch** hoặc **Publish to GitHub**.
7. Đăng nhập GitHub trong VS Code nếu được yêu cầu, chọn tài khoản, tên repository và chế độ Public/Private.
8. Xác nhận Publish. Những lần sau, dùng **Commit** rồi **Sync Changes** hoặc **Push** trong Source Control.

Không đưa mật khẩu, token, khóa API hoặc dữ liệu bệnh nhân thật lên repository. Nên dùng repository Private nếu dự án có dữ liệu cá nhân.


## Hồ sơ sức khỏe cá nhân
- Bấm vào khu vực hồ sơ ở thanh bên để cập nhật thông tin cá nhân, ngày sinh, giới tính, nhóm máu, liên hệ khẩn cấp, dị ứng và bệnh nền.
- Có thể thêm và xóa các lần khám, chẩn đoán, điều trị trong phần lịch sử khám/bệnh án.
- Danh sách thuốc đang trong thời gian sử dụng được lấy tự động từ lịch nhắc uống thuốc.
- Dữ liệu hồ sơ và lịch sử khám được lưu trong localStorage của trình duyệt trên thiết bị hiện tại. Đây là bản lưu cục bộ, chưa đồng bộ giữa nhiều thiết bị hoặc tài khoản.

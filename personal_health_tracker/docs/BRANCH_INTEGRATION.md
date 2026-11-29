# Nhật ký chọn lọc và kết hợp các nhánh

Mục tiêu là một ứng dụng FastAPI + SQLite, một URL, một trang có menu chuyển khu vực chức năng. Không ghép nguyên các ứng dụng Flask/Streamlit độc lập vì chúng có schema, đăng nhập và cơ sở dữ liệu riêng.

| Nhánh nguồn | Nội dung đã chọn | Cách tích hợp |
|---|---|---|
| `chatbot` | `bot.py`, `mo_hinh.npz`, `tu_dien.csv`, `dong_nghia.csv`, `phan_loai_do_tuoi.csv` | Đặt trong `app/symptom_engine`; giữ thuật toán Naive Bayes gốc, bổ sung bản dịch và NLP trích xuất. Nhánh nguồn được giữ nguyên. |
| `Phân-tích-triệu-chứng` | Tìm kiếm/lọc danh mục triệu chứng và trải nghiệm nhập triệu chứng | Chuyển thành danh mục động lấy từ 377 nhãn của mô hình. Không dùng mảng bệnh và quy tắc hard-code trong `script.js` để quyết định bệnh. |
| `Nhắc-lịch-uống-thuốc` | Lịch thuốc, giờ uống, ngày bắt đầu/kết thúc, nhắc và theo dõi đã uống | Chuyển thành API FastAPI/SQLite dùng chung tài khoản; thêm nhật ký đã uống và thông báo trình duyệt khi trang đang mở. |
| `Nhắc-tái-khám` | Thông tin bác sĩ, địa điểm, giờ hẹn, nhắc trước | Chuyển thành yêu cầu khám mô phỏng trong cùng cơ sở dữ liệu, có thông báo trình duyệt; không dùng file JSON riêng hoặc tuyên bố đặt được lịch bệnh viện thật. |
| `feature/personal-health-tracker` | Hồ sơ, số đo, xu hướng, cảnh báo, phân quyền, chia sẻ, báo cáo | Đã là nền tảng ứng dụng trên `main`; giữ và mở rộng. |
| `feature/integrated-health-system` | Kết nối chatbot, lịch thuốc, lịch khám và trợ lý cá nhân | Giữ các route tích hợp hiện có, tiếp tục harden quyền truy cập và giao diện. |
| `fix/actions-website-summary`, `fix/manual-render-deploy` | Các bản workflow cũ | Không merge nguyên nhánh đã lỗi thời; giữ workflow hiện hành trên `main`. |

## Lý do không merge nguyên ZIP

Hai nhánh nhắc thuốc/tái khám chứa ứng dụng và cơ sở dữ liệu riêng. Copy nguyên ZIP sẽ tạo hai hệ đăng nhập và hai nguồn dữ liệu, không phải một sản phẩm thống nhất. Các luồng nghiệp vụ phù hợp đã được chuyển vào API FastAPI hiện tại; các file ZIP gốc không bị sửa hoặc xóa.

# Ứng dụng theo dõi sức khỏe cá nhân

**Chỉ có một ứng dụng chính để chạy:** FastAPI + SQLite tại thư mục `personal_health_tracker/app`, được mở qua entry point ở thư mục gốc `main.py`.

Không chạy các bản thử nghiệm độc lập trong nhánh `chatbot` (Flask `app.py`), không mở trực tiếp các file HTML trong `static/` hoặc `templates/`. Những bản đó là mã nguồn cũ/độc lập, không phải website tích hợp.

## Chạy trên Windows 11 (PowerShell)

Mở Terminal tại thư mục gốc sau khi clone nhánh `main`:

```powershell
git switch main
git pull origin main
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Trong `.env`, thay `JWT_SECRET` bằng chuỗi ngẫu nhiên riêng dài ít nhất 32 ký tự. Ứng dụng mặc định dùng SQLite tại `personal_health_tracker/health_tracker.db`.

Khởi chạy từ **thư mục gốc repository**:

```powershell
uvicorn main:app --reload
```

Mở website: http://127.0.0.1:8000

Tài liệu API: http://127.0.0.1:8000/docs

> Không dùng `python app.py`, `flask run`, `python bot.py`, hoặc mở `templates/index.html` để chạy website tích hợp. Các lệnh đó thuộc bản chatbot Flask cũ và chỉ mở riêng chức năng phân tích triệu chứng.

## Tài khoản demo

| Vai trò | Tên đăng nhập | Mật khẩu |
|---|---|---|
| Quản trị viên | `admin_demo` | `AdminDemo!2026` |
| Người dùng | `user_demo` | `UserDemo!2026` |
| Người xem | `viewer_demo` | `ViewerDemo!2026` |

Chỉ dùng dữ liệu giả lập và tài khoản demo để kiểm thử.

## Chức năng trong website tích hợp

- Đăng ký, đăng nhập và phân quyền quản trị viên / người dùng / người xem.
- Hồ sơ cá nhân; ghi nhận huyết áp, cân nặng, đường huyết, nhịp tim và giấc ngủ.
- Biểu đồ xu hướng, mục tiêu, ngưỡng cá nhân và cảnh báo.
- Chatbot hội thoại nhiều lượt kiểu ChatGPT cho khách không đăng nhập và người dùng đã đăng nhập; hỗ trợ chào hỏi, mô tả triệu chứng tự nhiên, hỏi phân biệt, hỏi lời khuyên và khôi phục lịch sử cá nhân.
- Chatbot cá nhân sau đăng nhập, chỉ đọc hồ sơ và số đo của tài khoản hiện tại; số đo dùng để phân tích xu hướng/ngưỡng cá nhân, không tự biến thành kết luận bệnh.
- Danh mục triệu chứng, nhận diện từ điển/đồng nghĩa và tùy chọn PhoBERT-SimCSE; giữ nguyên mô hình Naive Bayes và bộ dữ liệu bệnh–triệu chứng.
- Lịch thuốc, ghi nhận đã uống, yêu cầu tái khám mô phỏng và nhắc trình duyệt.
- Lịch sử chatbot cá nhân được lưu riêng theo tài khoản tối đa 90 ngày; phiên khách hết hạn sau 12 giờ.
- Chia sẻ dữ liệu có đồng ý, xem dữ liệu được chia sẻ, xuất Excel/PDF.

Các mục chức năng được điều hướng trong cùng trang; sau khi đăng nhập, thanh điều hướng sẽ hiện theo vai trò.

## Kiểm thử

Từ thư mục gốc:

```powershell
pytest -q personal_health_tracker/tests
python personal_health_tracker/scripts/audit_translations.py
```

Để bật PhoBERT-SimCSE (tùy chọn, cần tải trọng số mô hình và có thể tốn RAM):

```powershell
pip install -r personal_health_tracker/requirements-phobert.txt
```

Mô hình ngữ nghĩa chỉ hỗ trợ nhận diện cụm triệu chứng; thuật toán xếp hạng bệnh vẫn là Naive Bayes hiện có. Ma trận huấn luyện không có tuổi/giới hoặc chỉ số sinh hiệu; tuổi/giới chỉ hiển thị theo nguồn tham khảo, còn số đo chỉ dùng để theo dõi xu hướng/ngưỡng cá nhân, không tự suy ra bệnh. Điểm xếp hạng không phải xác suất mắc bệnh đã hiệu chuẩn.

## Cấu trúc chính

- `main.py`: entry point duy nhất cho website tích hợp.
- `personal_health_tracker/app/main.py`: FastAPI, xác thực, hồ sơ, chỉ số, báo cáo.
- `personal_health_tracker/app/integrated.py`: chatbot, phân tích triệu chứng, thuốc, tái khám và chia sẻ.
- `personal_health_tracker/app/static/index.html`: giao diện một trang và chatbot hai cột kiểu ChatGPT.
- `personal_health_tracker/app/symptom_engine/conversation.py`: lớp điều phối hội thoại tự nhiên và lời khuyên chăm sóc hỗ trợ.
- `personal_health_tracker/docs/CHATBOT_CONVERSATIONAL_DESIGN.md`: phân tích và thiết kế hội thoại.
- `personal_health_tracker/docs/CHATBOT_COMPARISON_RESEARCH.md`: so sánh tài liệu y tế công khai.
- `personal_health_tracker/app/symptom_engine/`: mô hình và dữ liệu chatbot.
- `personal_health_tracker/tests/`: kiểm thử API, bảo mật và tính năng.

## Giới hạn cần biết

- Đây là ứng dụng đồ án với dữ liệu demo, không phải thiết bị y tế, không chẩn đoán và không kê đơn.
- Yêu cầu tái khám chỉ được lưu mô phỏng, không gửi tới bệnh viện.
- Thông báo trình duyệt chỉ hoạt động khi trang đang mở và được cấp quyền.
- SQLite mặc định lưu trên máy đang chạy ứng dụng. Khi triển khai máy chủ, cần cấu hình ổ đĩa/database có lưu trữ bền vững.

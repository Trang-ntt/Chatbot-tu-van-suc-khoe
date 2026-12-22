# Ứng dụng theo dõi sức khỏe cá nhân

Ứng dụng FastAPI + SQLite phục vụ đồ án Chủ đề 3. Đây là module độc lập đặt trong repository HealthBot hiện có để không làm hỏng các chức năng cũ.

## Chức năng
- Đăng ký, đăng nhập bằng JWT; vai trò `admin`, `user`, `viewer`.
- Hồ sơ cá nhân: ngày sinh, giới tính, chiều cao, tiền sử, mục tiêu.
- Nhập thủ công và CSV: huyết áp (tâm thu/tâm trương), cân nặng, đường huyết, nhịp tim, giấc ngủ.
- Ngưỡng cảnh báo do người dùng cấu hình, có tên nguồn tham khảo và URL; cảnh báo khi vượt ngưỡng hoặc thay đổi đột ngột.
- Xu hướng ngày/tuần/tháng: trung bình trượt, hồi quy tuyến tính, Z-score khi đủ dữ liệu.
- Nhắc đo chỉ số, uống thuốc, vận động; quản lý lịch thuốc riêng, giờ nhắc, ngày bắt đầu/kết thúc và ghi nhận đã uống.
- Chia sẻ dữ liệu với tài khoản viewer bằng sự đồng ý rõ ràng; có thể thu hồi.
- Xuất Excel và PDF.
- Chatbot triệu chứng dùng mô hình Naive Bayes gốc từ nhánh `chatbot`; khách có thể dùng riêng, chatbot cá nhân cần đăng nhập và chỉ đọc dữ liệu theo user id trong JWT. Danh mục 377 triệu chứng có tìm kiếm và nhập nhanh.
- Bộ trích xuất triệu chứng có từ điển/biến thể tiếng Việt và tùy chọn PhoBERT-SimCSE để so khớp ngữ nghĩa; NLP chỉ trích xuất triệu chứng, Naive Bayes mới xếp hạng bệnh.
- Yêu cầu đặt lịch khám mô phỏng có bác sĩ/địa điểm mong muốn, thời gian và nhắc trước; có thể xem/hủy khi còn chờ. Không kết nối bệnh viện và không xác nhận lịch thật.
- Dữ liệu demo hoàn toàn giả lập.

## Chạy trên Windows
Mở terminal tại thư mục repository:

```powershell
cd personal_health_tracker
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

Mở http://127.0.0.1:8000 và tài liệu API tại http://127.0.0.1:8000/docs.

Đặt `JWT_SECRET` trong file `.env` thành chuỗi ngẫu nhiên riêng dài tối thiểu 32 ký tự. Khi triển khai production, đặt thêm `APP_ENV=production`; ứng dụng sẽ từ chối khởi động nếu còn dùng secret mặc định hoặc giá trị placeholder trong `.env.example`. Khi chạy demo/local có thể giữ môi trường mặc định, nhưng không dùng secret mặc định cho dữ liệu thật. Không commit file `.env`.

## Triển khai production

Cấu hình Render trong `render.yaml` đặt `APP_ENV=production`, tự sinh `JWT_SECRET` và tắt nạp tài khoản demo. Khi triển khai ở nền tảng khác, cũng phải đặt `APP_ENV=production` và cung cấp secret riêng dài tối thiểu 32 ký tự.

Lưu ý: cấu hình Render hiện tại dùng `DATABASE_PATH=/tmp/health_tracker.db` trên gói free; thư mục `/tmp` không phải lưu trữ bền vững và dữ liệu có thể mất khi dịch vụ khởi động lại hoặc triển khai lại. Cấu hình này chỉ phù hợp demo với dữ liệu giả lập. Trước khi lưu dữ liệu thật, phải chuyển sang database/lưu trữ bền vững, có backup và kiểm tra khôi phục.

## Tạo tài khoản demo (dữ liệu giả lập)

Ứng dụng không tự tạo tài khoản demo khi khởi động. Đây là mặc định an toàn để tránh tài khoản quản trị có mật khẩu mẫu xuất hiện trên môi trường triển khai.

Chỉ bật dữ liệu demo trên máy local/trình diễn bằng cách đặt trong file `.env`:

```env
SEED_DEMO_DATA=1
```

Sau đó khởi động lại ứng dụng. Hoặc tạo dữ liệu demo một lần bằng lệnh:

```powershell
python -m app.seed_demo
```

Khi triển khai production, giữ `SEED_DEMO_DATA=0` hoặc không khai báo biến này. Không sử dụng các tài khoản demo bên dưới trên hệ thống có dữ liệu thật.

Tài khoản:
- Admin: `admin_demo` / `AdminDemo!2026`
- Người dùng: `user_demo` / `UserDemo!2026`
- Người thân/bác sĩ xem được chia sẻ: `viewer_demo` / `ViewerDemo!2026`

Chỉ dùng các tài khoản và dữ liệu này để trình diễn. Đổi mật khẩu và JWT secret trước khi triển khai thực tế.

## API chính
| Nhóm | Endpoint |
|---|---|
| Auth | `POST /api/auth/register`, `POST /api/auth/login` |
| Hồ sơ | `GET/PUT /api/profile` |
| Chỉ số | `GET/POST /api/metrics`, `DELETE /api/metrics/{id}`, `POST /api/metrics/import-csv` |
| Ngưỡng/cảnh báo | `GET/POST /api/thresholds`, `GET /api/alerts`, `GET /api/alerts/history`, `PATCH /api/alerts/{id}/acknowledge` |
| Mục tiêu | `GET/POST /api/goals` |
| AI xu hướng | `GET /api/analytics/trends?metric=weight&period=week` (day/week/month/all) |
| Nhắc nhở | `GET/POST /api/reminders`, `DELETE /api/reminders/{id}` |
| Danh mục/NLP triệu chứng | `GET /api/symptoms/catalog`, `GET /api/symptoms/nlp-status` |
| Chatbot triệu chứng (khách) | `POST /api/symptoms/start`, `POST /api/symptoms/message` |
| Chatbot cá nhân (đăng nhập) | `POST /api/assistant/start`, `POST /api/assistant/message` |
| Yêu cầu khám mô phỏng | `GET/POST /api/appointments`, `GET /api/appointments/due`, `DELETE /api/appointments/{id}` |
| Lịch thuốc | `GET/POST /api/medications`, `GET /api/medications/due`, `GET /api/medications/{id}/logs`, `DELETE /api/medications/{id}`, `POST /api/medications/{id}/taken` |
| Chia sẻ | `GET/POST /api/shares`, `DELETE /api/shares/{id}`, `GET /api/shared/{owner_id}/metrics` |
| Báo cáo | `GET /api/reports/export.xlsx`, `GET /api/reports/export.pdf` |

## Bảo mật và giới hạn
- Mỗi truy vấn dữ liệu cá nhân được lọc theo user id từ JWT; không tin user id truyền từ trình duyệt.
- Viewer chỉ xem các chỉ số của chủ tài khoản khi có bản ghi chia sẻ đang hiệu lực và đúng phạm vi quyền.
- Admin quản lý hệ thống; không mặc định được đọc dữ liệu sức khỏe riêng tư.
- Ngưỡng là cấu hình tham khảo, không phải chẩn đoán. Huyết áp/đường huyết phụ thuộc tuổi, bệnh nền, thời điểm đo và hướng dẫn chuyên môn; không dùng một ngưỡng chung cho mọi người.
- Cảnh báo nguy hiểm cần liên hệ cơ sở y tế/cấp cứu tại địa phương; ứng dụng không chẩn đoán, không kê đơn.
- Phân tích AI trong bản này là thuật toán giải thích xu hướng (moving average, linear regression, Z-score), không phải mô hình chẩn đoán và không gọi LLM API.
- Lịch thuốc có thông báo trình duyệt khi trang đang mở và người dùng cấp quyền; không có push/email/SMS khi đóng trang hoặc tắt máy. Lịch nhắc cũ chỉ lưu/hiển thị trong ứng dụng.
- Chatbot cá nhân cần hồ sơ có ngày sinh và giới tính Nam/Nữ để tạo phiên; khách vẫn dùng được phân tích triệu chứng độc lập. Ma trận `data_en.csv` dùng cho mô hình bệnh không chứa tuổi/giới, vì vậy không tự đặt hệ số tuổi/giới vào điểm. Bảng tuổi riêng chỉ có thông tin tham khảo cho một số bệnh; không dùng để loại trừ bệnh.
- Kết quả bệnh kèm các triệu chứng đã xác nhận và tần suất có điều kiện trong dữ liệu huấn luyện; tần suất này không phải xác suất mắc bệnh.
- Cảnh báo cấp cứu được kiểm tra trước câu hỏi tiếp theo. Dấu hiệu cần đánh giá sớm được tách khỏi cảnh báo cấp cứu để tránh báo động quá mức.
- PhoBERT-SimCSE là tùy chọn tải khi dùng; nếu thiếu gói/mô hình hoặc không có kết nối tải mô hình, ứng dụng dùng bộ từ điển. Cài `requirements-phobert.txt` để bật đầy đủ; cần kiểm chứng độ chính xác trích xuất trên bộ câu tiếng Việt gán nhãn trước khi dùng thực tế.

## Nguồn tham khảo ngưỡng và khuyến nghị
Các nguồn dưới đây được đưa vào tài liệu để người làm đồ án tra cứu và ghi nguồn cho cấu hình phù hợp. Không mã hóa các ngưỡng này thành kết luận y khoa cố định:
1. WHO – Hypertension: https://www.who.int/news-room/fact-sheets/detail/hypertension
2. WHO – Diabetes: https://www.who.int/news-room/fact-sheets/detail/diabetes
3. WHO – Physical activity: https://www.who.int/news-room/fact-sheets/detail/physical-activity
4. CDC – About Sleep: https://www.cdc.gov/sleep/about/index.html

## Kiểm thử
Chạy: `pytest -q`. Xem `docs/TEST_PLAN.md` và `docs/AI_USAGE.md`.


## Bật NLP ngữ nghĩa PhoBERT

Mặc định ứng dụng luôn chạy được bằng từ điển tiếng Việt. Để bật bộ mã hóa ngữ nghĩa PhoBERT-SimCSE trên máy có đủ RAM và kết nối tải mô hình:

```powershell
pip install -r requirements-phobert.txt
```

Trong file `.env`:

```env
PHOBERT_SEMANTIC=1
PHOBERT_MODEL=VoVanPhuc/sup-SimCSE-VietNamese-phobert-base
PHOBERT_DEVICE=cpu
PHOBERT_SIMILARITY_THRESHOLD=0.78
PHOBERT_SIMILARITY_MARGIN=0.04
```

Mô hình chỉ so khớp câu tiếng Việt với tên/biến thể triệu chứng. Nó không đưa ra bệnh. Trọng số có khoảng 135 triệu tham số, vì vậy nên bật trên máy có đủ RAM; không nên ép tải trên gói máy chủ miễn phí ít bộ nhớ. Nếu không tải được mô hình, API `/api/symptoms/nlp-status` cho biết trạng thái và ứng dụng tự dùng từ điển. Ngưỡng tương đồng là tham số kỹ thuật ban đầu, cần hiệu chỉnh trên tập câu tiếng Việt được gán nhãn; không coi là độ chính xác y khoa.

## Đánh giá thuật toán

Xem `docs/ALGORITHM_BENCHMARK.md` và chạy `pip install -r requirements-evaluation.txt`, sau đó:

```powershell
python scripts/benchmark_algorithms.py --data path/to/data_en.csv
```

Script dùng cùng một phép chia train/test, cùng 2.000 mẫu test cố định cho mô hình Naive Bayes hiện tại, Bernoulli Naive Bayes và Multinomial Naive Bayes. Dữ liệu gốc không bị sửa.

## Chạy demo bằng GitHub Codespaces

1. Trên trang repository chọn **Code → Codespaces → Create codespace on main**.
2. Chờ cài thư viện; ứng dụng tự chạy ở cổng 8000 (tab **Ports**).

Giới hạn: đây là bản demo, không dùng cho dữ liệu sức khỏe thật. Cấu hình Render hiện lưu SQLite ở `/tmp`, dữ liệu sẽ mất khi dịch vụ khởi động lại.

## Chỉnh sửa dữ liệu

`PUT` cho `/api/profile`, `/api/metrics/{id}`, `/api/reminders/{id}`, `/api/appointments/{id}`, `/api/medications/{id}`, `/api/shares/{id}`, `/api/account` (email), `/api/account/password`. Xem tài liệu API đầy đủ tại `/docs` khi ứng dụng đang chạy.

Đổi mật khẩu sẽ làm mọi phiên đăng nhập cũ hết hiệu lực.

## Sao lưu và khôi phục

```bash
python scripts/backup_db.py health_tracker.db backup.db   # sao lưu
python scripts/backup_db.py backup.db health_tracker.db   # khôi phục (dừng ứng dụng trước)
```

## Lưu dữ liệu bền vững trên Render

Cần gói trả phí có persistent disk: gắn disk (ví dụ tại `/var/data`) và đặt `DATABASE_PATH=/var/data/health_tracker.db`.

## Cài đặt và chạy (tại thư mục gốc repository)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # thay JWT_SECRET
uvicorn main:app --port 8000
```

Docker:

```bash
docker build -t healthbot .
docker run -p 8000:8000 -e JWT_SECRET="chuoi-ngau-nhien-it-nhat-32-ky-tu" -v healthbot-data:/data healthbot
```

Tài liệu: `docs/ARCHITECTURE.md`, `docs/SECURITY.md`, `docs/TEST_REPORT.md`.

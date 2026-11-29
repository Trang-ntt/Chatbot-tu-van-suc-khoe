# So sánh thuật toán chatbot triệu chứng

## Dữ liệu và cách chia

- Nguồn: tệp gốc `data_en.zip` của dự án, giải nén thành `data_en.csv`.
- Kích thước của phiên bản được dùng trong lần chạy này: **246.945 bản ghi × 378 cột** (1 cột bệnh + 377 triệu chứng), **773 nhóm bệnh**.
- SHA-256 của `data_en.zip`: `75050587b12c781dd01a281313549324e3ea70545d5a41ba5b2c0cf4e7bd6aac`.
- Chia train/test phân tầng theo bệnh có ít nhất 2 mẫu, `random_state=42`; các lớp chỉ có 1 mẫu được giữ trong train vì không thể phân tầng.
- Tập hold-out có 49.386 mẫu. Để đánh giá nhanh và tái lập, lấy cùng 2.000 mẫu test cố định (seed 42) cho tất cả thuật toán.
- Chỉ số: Top-1, Top-3, Top-5 accuracy và macro-F1.

## Kết quả đã chạy

| Thuật toán | Top-1 | Top-3 | Top-5 | Macro-F1 |
|---|---:|---:|---:|---:|
| Naive Bayes gốc của dự án (chỉ cộng triệu chứng có, không tự coi mọi triệu chứng không được nhắc là phủ định) | **87,035%** | **96,394%** | **98,206%** | **0,82993** |
| Bernoulli Naive Bayes (có tính cả đặc trưng vắng mặt) | 86,717% | 95,985% | 97,799% | 0,70910 |
| Multinomial Naive Bayes | 85,063% | 95,005% | 97,273% | 0,72306 |

**Quyết định:** giữ mô hình Naive Bayes gốc làm bộ xếp hạng bệnh vì đạt kết quả cao nhất trên cùng tập test này. Không tăng điểm bằng hệ số tự đặt. Kết quả chỉ phản ánh khả năng khớp lại ma trận dữ liệu, không phải độ chính xác chẩn đoán lâm sàng.

## Chạy lại

Cài thư viện đánh giá:

```powershell
pip install -r requirements-evaluation.txt
```

Giải nén tệp dữ liệu gốc và chạy:

```powershell
python scripts/benchmark_algorithms.py --data "D:\du_lieu\data_en.csv" --sample-size 2000 --seed 42 --output benchmark.json
```

Script không ghi đè dữ liệu và không tự thay mô hình đang chạy. Mặc định script chạy toàn bộ hold-out; có thể thêm `--sample-size 2000` để kiểm tra nhanh, nhưng số liệu báo cáo chính thức nên dùng toàn bộ test.

## Giới hạn

- Ma trận này có bệnh/triệu chứng nhưng không có tuổi, giới tính hoặc câu tự nhiên tiếng Việt. Vì vậy nó không thể chứng minh tác động của tuổi/giới hoặc chất lượng trích xuất PhoBERT.
- Mẫu test có thể chứa các mẫu rất giống nhau trong dữ liệu tổng hợp. Kết quả cần được bổ sung bằng test ngoài phân phối và bộ câu tiếng Việt do người gán nhãn.
- Điểm phần trăm do chatbot hiển thị là thứ hạng tương đối trong mô hình, không phải xác suất mắc bệnh.

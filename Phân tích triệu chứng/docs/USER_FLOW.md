# Luồng người dùng

```mermaid
flowchart TD
  A[Mở trang] --> B[Chọn triệu chứng, tuổi, giới, thời gian, mức độ]
  B --> C[Phân tích] --> D[Kết quả + cảnh báo dấu hiệu nguy hiểm]
  A --> E[Nhập chỉ số hoặc nhập file CSV]
  F[Thiết lập ngưỡng và mục tiêu] --> G
  E --> G{Kiểm tra ngưỡng và thay đổi đột ngột}
  G -->|Trong ngưỡng| H[Lưu vào lịch sử]
  G -->|Vượt| I[Cảnh báo] --> H
  G -->|Nguy hiểm| J[Hướng dẫn đến cơ sở y tế] --> H
  H --> K[Biểu đồ ngày/tuần/tháng và nhận xét xu hướng]
```

## Luồng mã
- Triệu chứng: `index.html` → `script.js` (`analyzeSymptoms` → `tinhDiem`), dữ liệu `du_lieu_bot.js`.
- Chỉ số: `health_tracker.js` (`readForm` → `validate` → lưu → `evaluate` trong `analytics.js`).
- Xu hướng: `renderTrend` → `aggregate`, `movingAverage`, `trend`, `zScoreAnomalies` → `chart`.

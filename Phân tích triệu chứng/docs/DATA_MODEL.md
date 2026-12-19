# Mô hình dữ liệu

Lưu trong localStorage, mỗi tài khoản một bộ khóa.

| Khóa | Nội dung |
|---|---|
| `health_metrics_records_<tài khoản>` | Danh sách bản ghi chỉ số |
| `health_metrics_thresholds_<tài khoản>` | Ngưỡng và mục tiêu người dùng đã sửa |
| `health_metrics_types_<tài khoản>` | Loại chỉ số tự thêm: id, label, unit, minVal, maxVal |

## Bản ghi (cũng là cột file CSV, trừ id)
| Trường | Ý nghĩa |
|---|---|
| id | Mã bản ghi |
| metricType | blood_pressure, weight, blood_glucose, heart_rate, sleep, custom_* |
| measuredAt | Thời điểm đo, `YYYY-MM-DDTHH:mm` (giờ địa phương) |
| value | Giá trị (trừ huyết áp) |
| systolic, diastolic | Huyết áp |
| unit | Đơn vị; đường huyết nhận mmol/L hoặc mg/dL (1 mmol/L = 18 mg/dL) |
| context | Đường huyết: fasting, postprandial, other |
| note | Ghi chú |

Cảnh báo không lưu kèm bản ghi mà tính lại khi hiển thị, nên luôn đúng sau khi sửa, xóa hoặc đổi ngưỡng.

## Ngưỡng mặc định và nguồn
| Chỉ số | Ngưỡng | Nguồn |
|---|---|---|
| Huyết áp cao | từ 140/90 | [Bộ Y tế, QĐ 3192/QĐ-BYT](https://kcb.vn/upload/2005611/20210723//huong_dan_chan_doan_dieu_tri_tha.pdf) |
| Huyết áp rất cao (nguy hiểm) | từ 180/110 (độ 3) | như trên |
| Huyết áp thấp | dưới 90/60 | [NHS](https://www.nhs.uk/conditions/low-blood-pressure-hypotension/) |
| Đường huyết đói / 2 giờ sau ăn | 5,6 / 7,8 mmol/L | [ADA](https://diabetes.org/about-diabetes/diagnosis) |
| Đường huyết thấp / rất thấp | dưới 3,9 / 3,0 mmol/L | [ADA](https://professional.diabetes.org/sites/dpro/files/2025-05/hypoglycemia-hcp-5-27-25.pdf) |
| Đường huyết quá cao | trên 11 mmol/L | [NHS](https://www.nhs.uk/conditions/high-blood-sugar-hyperglycaemia/) |
| Nhịp tim nghỉ | 60-100 | [Mayo Clinic](https://www.mayoclinic.org/healthy-lifestyle/fitness/expert-answers/heart-rate) |
| Giấc ngủ | tối thiểu 7 giờ | [CDC](https://www.cdc.gov/sleep/about/) |

Do nhóm tự đặt, không có nguồn: cân nặng 40-120 kg, giấc ngủ tối đa 9 giờ, mức thay đổi đột ngột (5-25%).
Tổ chức WHO chưa được dùng làm nguồn trực tiếp.

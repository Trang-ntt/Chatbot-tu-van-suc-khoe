"""Explainable trend calculations; outputs are informational, not diagnoses."""
from math import sqrt
from statistics import mean, pstdev


def analyze_series(values: list[float]) -> dict:
    clean = [float(v) for v in values if v is not None]
    if not clean:
        return {"count": 0, "moving_average": [], "slope": 0.0,
                "trend": "chưa đủ dữ liệu", "z_scores": [], "outliers": [],
                "explanation": "Chưa có dữ liệu để phân tích."}
    window = min(3, len(clean))
    moving = [round(mean(clean[max(0, i-window+1):i+1]), 2) for i in range(len(clean))]
    # OLS slope with equally spaced observations; unit is value per observation.
    xs = list(range(len(clean)))
    xbar, ybar = mean(xs), mean(clean)
    denom = sum((x-xbar)**2 for x in xs)
    slope = sum((x-xbar)*(y-ybar) for x, y in zip(xs, clean)) / denom if denom else 0.0
    if len(clean) < 3:
        trend = "chưa đủ dữ liệu"
    elif slope > max(abs(ybar) * 0.01, 0.01):
        trend = "tăng"
    elif slope < -max(abs(ybar) * 0.01, 0.01):
        trend = "giảm"
    else:
        trend = "tương đối ổn định"
    sd = pstdev(clean) if len(clean) > 1 else 0.0
    z = [round((v-ybar)/sd, 2) if sd else 0.0 for v in clean]
    outliers = [i for i, score in enumerate(z) if len(clean) >= 5 and abs(score) >= 2.5]
    advice = {
        "tăng": "Chỉ số có xu hướng tăng trong các lần ghi nhận. Hãy tiếp tục đo đúng cách, theo dõi cùng điều kiện và trao đổi với nhân viên y tế nếu xu hướng kéo dài.",
        "giảm": "Chỉ số có xu hướng giảm trong các lần ghi nhận. Hãy theo dõi thêm và đối chiếu với mục tiêu cá nhân đã được chuyên môn tư vấn.",
        "tương đối ổn định": "Chỉ số tương đối ổn định trong dữ liệu hiện có. Tiếp tục ghi nhận đều đặn.",
        "chưa đủ dữ liệu": "Cần thêm các lần đo được ghi nhận đều đặn để đánh giá xu hướng."
    }[trend]
    return {"count": len(clean), "moving_average": moving, "slope": round(slope, 4),
            "trend": trend, "z_scores": z, "outliers": outliers,
            "explanation": advice,
            "method": "Trung bình trượt tối đa 3 mẫu, hồi quy tuyến tính OLS và Z-score (chỉ đánh dấu khi có ít nhất 5 mẫu).",
            "disclaimer": "Kết quả thống kê tham khảo, không phải chẩn đoán hoặc lời khuyên điều trị."}


# Các hàm bổ sung được chuẩn hóa từ nhánh Phân-tích-triệu-chứng.
# Dữ liệu đầu vào dùng tên cột thống nhất với bảng metrics trong db.py.
from datetime import datetime, timedelta, timezone
from statistics import fmean


def to_mmol(value: float, unit: str | None) -> float:
    """Đổi đường huyết mg/dL sang mmol/L; đơn vị khác giữ nguyên."""
    return float(value) / 18 if unit == "mg/dL" else float(value)


def _record_time(record: dict) -> datetime:
    """Parse measured_at as timezone-aware for safe chronological ordering.

    Existing offsets are preserved so calendar aggregation keeps the recorded
    local date. Legacy naive timestamps are interpreted as UTC; new clients
    should send timezone-aware ISO 8601 timestamps.
    """
    value = record.get("measured_at") or record.get("measuredAt")
    if not value:
        raise ValueError("Bản ghi thiếu measured_at.")
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError("measured_at phải là thời gian ISO 8601 hợp lệ.") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _record_values(record: dict) -> list[float]:
    """Trả về giá trị chính và giá trị phụ nếu có (ví dụ huyết áp)."""
    primary = record.get("value")
    if primary is None:
        raise ValueError("Bản ghi thiếu value.")
    values = [float(primary)]
    secondary = record.get("secondary_value")
    if secondary is not None:
        values.append(float(secondary))
    return values


def aggregate_records(records: list[dict], period: str = "day") -> list[dict]:
    """Gộp các bản ghi metrics theo ngày, tuần hoặc tháng."""
    if period not in {"day", "week", "month"}:
        raise ValueError("period phải là day, week hoặc month.")
    groups: dict[str, list[list[float]]] = {}
    for record in sorted(records, key=_record_time):
        moment = _record_time(record)
        if period == "month":
            label = moment.strftime("%Y-%m")
        elif period == "week":
            monday = moment.date() - timedelta(days=moment.weekday())
            label = monday.isoformat()
        else:
            label = moment.date().isoformat()
        groups.setdefault(label, []).append(_record_values(record))

    result = []
    for label, rows in groups.items():
        width = max(len(row) for row in rows)
        columns = [[row[i] for row in rows if len(row) > i] for i in range(width)]
        result.append({
            "label": label,
            "values": [round(fmean(column), 4) for column in columns],
            "count": len(rows),
        })
    return result


def analyze_metric_records(records: list[dict]) -> dict:
    """Phân tích xu hướng theo thời gian; không đưa ra chẩn đoán y khoa."""
    ordered = sorted(records, key=_record_time)
    if not ordered:
        return {"count": 0, "trend": "chưa đủ dữ liệu", "change_pct": 0.0,
                "slope_per_week": 0.0, "disclaimer":
                "Kết quả thống kê tham khảo, không phải chẩn đoán."}
    values = [_record_values(row)[0] for row in ordered]
    base = analyze_series(values)
    if len(ordered) < 3:
        return {**base, "change_pct": 0.0, "slope_per_week": 0.0}
    first = _record_time(ordered[0])
    xs = [(_record_time(row) - first).total_seconds() / 86400 for row in ordered]
    xbar, ybar = mean(xs), mean(values)
    denominator = sum((x - xbar) ** 2 for x in xs)
    slope = (sum((x - xbar) * (y - ybar) for x, y in zip(xs, values)) / denominator
             if denominator else 0.0)
    change_pct = (slope * xs[-1] / abs(ybar) * 100) if ybar else 0.0
    direction = "tương đối ổn định" if abs(change_pct) < 5 else (
        "tăng" if change_pct > 0 else "giảm")
    return {**base, "trend": direction, "change_pct": round(change_pct, 2),
            "slope_per_week": round(slope * 7, 4),
            "disclaimer": "Kết quả thống kê tham khảo, không phải chẩn đoán hoặc lời khuyên điều trị."}

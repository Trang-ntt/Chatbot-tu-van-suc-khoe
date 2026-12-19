"""Xử lý chỉ số sức khỏe: cảnh báo, gộp theo kỳ, xu hướng.

Cùng cách tính với app/static/analytics.js (bản chạy trên trình duyệt).
Chỉ dùng thư viện chuẩn, có thể import vào backend FastAPI của nhóm.
"""
from __future__ import annotations

import csv
import math
from datetime import datetime, timedelta
from pathlib import Path
from statistics import fmean, pstdev

MGDL_PER_MMOL = 18

DEFAULT_THRESHOLDS = {
    "blood_pressure": {"systolicMin": 90, "systolicMax": 140, "diastolicMin": 60,
                       "diastolicMax": 90, "suddenEnabled": True, "suddenPct": 20},
    "weight": {"minVal": 40, "maxVal": 120, "suddenEnabled": True, "suddenPct": 5},
    "blood_glucose": {"unit": "mmol/L", "fasting": {"minVal": 3.9, "maxVal": 5.6},
                      "postprandial": {"minVal": 3.9, "maxVal": 7.8},
                      "other": {"minVal": 3.9, "maxVal": 11},
                      "suddenEnabled": True, "suddenPct": 25},
    "heart_rate": {"minVal": 60, "maxVal": 100, "suddenEnabled": True, "suddenPct": 25},
    "sleep": {"minVal": 7, "maxVal": 9, "suddenEnabled": True, "suddenPct": 25},
}


def to_mmol(value: float, unit: str | None) -> float:
    return value / MGDL_PER_MMOL if unit == "mg/dL" else value


def series_of(record: dict) -> list[float]:
    if record["metricType"] == "blood_pressure":
        return [record["systolic"], record["diastolic"]]
    if record["metricType"] == "blood_glucose":
        return [to_mmol(record["value"], record.get("unit"))]
    return [record["value"]]


def _time(record: dict) -> datetime:
    return datetime.fromisoformat(record["measuredAt"])


def sort_by_time(records: list[dict]) -> list[dict]:
    return sorted(records, key=_time)


def find_previous(records: list[dict], record: dict) -> dict | None:
    """Lần đo liền trước theo thời điểm đo, cùng loại (và cùng bối cảnh)."""
    kind = record["metricType"]
    older = [r for r in sort_by_time(records)
             if r is not record and r["metricType"] == kind and _time(r) < _time(record)
             and (kind != "blood_glucose" or r.get("context") == record.get("context"))]
    return older[-1] if older else None


def evaluate(record: dict, records: list[dict], config: dict | None = None) -> list[str]:
    """Trả về mã cảnh báo: high, low, sudden, danger, advice."""
    kind = record["metricType"]
    cfg = config or DEFAULT_THRESHOLDS[kind]
    values = series_of(record)
    if kind == "blood_glucose":
        part = cfg[record.get("context") or "fasting"]
        limits = [(to_mmol(part["minVal"], cfg["unit"]), to_mmol(part["maxVal"], cfg["unit"]))]
    elif kind == "blood_pressure":
        limits = [(cfg["systolicMin"], cfg["systolicMax"]), (cfg["diastolicMin"], cfg["diastolicMax"])]
    else:
        limits = [(cfg["minVal"], cfg["maxVal"])]

    codes = []
    for value, (low, high) in zip(values, limits):
        is_high = value >= high if kind == "blood_pressure" else value > high + 1e-9
        if is_high:
            codes.append("high")
        elif value < low - 1e-9:
            codes.append("low")

    previous = find_previous(records, record)
    if previous and cfg["suddenEnabled"]:
        pct = max((abs(v - p) / p * 100 if p else 0)
                  for v, p in zip(values, series_of(previous)))
        if pct >= cfg["suddenPct"]:
            codes.append("sudden")

    danger = ((kind == "blood_pressure" and (values[0] >= 180 or values[1] >= 110))
              or (kind == "blood_glucose" and (values[0] < 3 or values[0] > 11)))
    if danger:
        codes.append("danger")
    elif kind == "heart_rate" and ("high" in codes or "low" in codes):
        codes.append("advice")
    return codes


def period_key(measured_at: str, period: str) -> str:
    moment = datetime.fromisoformat(measured_at)
    if period == "month":
        return moment.strftime("%Y-%m")
    if period == "week":
        moment -= timedelta(days=moment.weekday())
    return moment.strftime("%Y-%m-%d")


def aggregate(records: list[dict], period: str = "day") -> list[dict]:
    groups: dict[str, list[list[float]]] = {}
    for record in sort_by_time(records):
        groups.setdefault(period_key(record["measuredAt"], period), []).append(series_of(record))
    return [{"label": label, "values": [fmean(column) for column in zip(*rows)]}
            for label, rows in groups.items()]


def moving_average(values: list[float], window: int = 3) -> list[float]:
    return [fmean(values[max(0, i - window + 1):i + 1]) for i in range(len(values))]


def linear_regression(xs: list[float], ys: list[float]) -> tuple[float, float]:
    mx, my = fmean(xs), fmean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else 0.0
    return slope, my - slope * mx


def trend(records: list[dict], index: int = 0) -> dict | None:
    ordered = sort_by_time(records)
    if len(ordered) < 3:
        return None
    xs = [(_time(r) - _time(ordered[0])).total_seconds() / 86400 for r in ordered]
    ys = [series_of(r)[index] for r in ordered]
    if not xs[-1]:
        return None
    slope, _ = linear_regression(xs, ys)
    change = slope * xs[-1] / fmean(ys) * 100
    direction = "stable" if abs(change) < 5 else "up" if change > 0 else "down"
    return {"slopePerWeek": slope * 7, "changePct": change, "direction": direction}


def z_score_anomalies(records: list[dict], limit: float = 2.5) -> list[dict]:
    if len(records) < 8:
        return []
    flagged = set()
    for column in zip(*(series_of(r) for r in records)):
        mean, deviation = fmean(column), pstdev(column)
        if deviation:
            flagged |= {i for i, v in enumerate(column) if abs((v - mean) / deviation) > limit}
    return [records[i] for i in sorted(flagged)]


def load_csv(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        for name in ("value", "systolic", "diastolic"):
            row[name] = float(row[name]) if row.get(name) else math.nan
    return rows

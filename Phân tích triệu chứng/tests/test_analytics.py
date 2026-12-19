import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import analytics as A  # noqa: E402


def glucose(value, at, unit="mmol/L", context="fasting"):
    return {"metricType": "blood_glucose", "value": value, "unit": unit,
            "context": context, "measuredAt": at}


def pressure(sys_, dia, at="2026-12-01T07:00"):
    return {"metricType": "blood_pressure", "systolic": sys_, "diastolic": dia, "measuredAt": at}


def test_khac_don_vi_khong_canh_bao_sai():
    first = glucose(5, "2026-12-01T07:00")
    second = glucose(90, "2026-12-02T07:00", unit="mg/dL")
    assert A.evaluate(second, [first, second]) == []


def test_lan_do_truoc_theo_thoi_gian_do():
    a = glucose(5, "2026-12-01T07:00")
    c = glucose(5.5, "2026-12-03T07:00")
    b = glucose(5.2, "2026-12-02T07:00")  # nhập bổ sung sau cùng
    assert A.find_previous([c, a, b], c) is b
    assert A.find_previous([c, a, b], a) is None


def test_chi_so_sanh_cung_boi_canh():
    a = glucose(4.0, "2026-12-01T07:00")
    b = glucose(7.5, "2026-12-01T09:00", context="postprandial")
    assert A.evaluate(b, [a, b]) == []


@pytest.mark.parametrize("record, expected", [
    (pressure(120, 80), []),
    (pressure(140, 80), ["high"]),
    (pressure(85, 55), ["low", "low"]),
    (pressure(182, 95), ["high", "high", "danger"]),
    (glucose(2.8, "2026-12-01T07:00"), ["low", "danger"]),
    ({"metricType": "heart_rate", "value": 120, "measuredAt": "2026-12-01T07:00"}, ["high", "advice"]),
])
def test_canh_bao(record, expected):
    assert A.evaluate(record, [record]) == expected


def test_thay_doi_dot_ngot():
    a, b = pressure(110, 70), pressure(135, 72, "2026-12-02T07:00")
    assert A.evaluate(b, [a, b]) == ["sudden"]


def test_gop_theo_ngay_tuan_thang():
    rows = [glucose(4, "2026-12-07T07:00"), glucose(6, "2026-12-07T19:00"),
            glucose(8, "2026-12-13T07:00"), glucose(9, "2026-12-14T07:00")]
    assert [p["values"][0] for p in A.aggregate(rows, "day")] == [5, 8, 9]
    assert [p["label"] for p in A.aggregate(rows, "week")] == ["2026-12-07", "2026-12-14"]
    assert A.aggregate(rows, "month")[0]["values"][0] == 6.75


def test_trung_binh_truot_va_hoi_quy():
    assert A.moving_average([1, 2, 3, 4]) == [1, 1.5, 2, 3]
    assert A.linear_regression([0, 1, 2], [1, 3, 5]) == (2, 1)


def test_xu_huong():
    days = [f"2026-12-0{d}T07:00" for d in range(1, 6)]
    assert A.trend([glucose(5 + i * 0.3, d) for i, d in enumerate(days)])["direction"] == "up"
    assert A.trend([glucose(5, d) for d in days])["direction"] == "stable"
    assert A.trend([glucose(5, days[0])]) is None


def test_du_lieu_mau_co_diem_bat_thuong():
    rows = [r for r in A.load_csv(ROOT / "data" / "sample_metrics.csv")
            if r["metricType"] == "blood_glucose"]
    assert len(rows) == 30
    assert [r["value"] for r in A.z_score_anomalies(rows)] == [8.9]


JS = r"""
const A = require(process.argv[1]);
const fs = require("fs");
const rows = A.parseCSV(fs.readFileSync(process.argv[2], "utf8"));
const out = {};
for (const type of Object.keys(A.METRICS)) {
  const rs = rows.filter(r => r.metricType === type);
  out[type] = {
    codes: rs.map(r => A.evaluate(r, rs, A.DEFAULT_THRESHOLDS[type]).map(w => w.type)),
    weeks: A.aggregate(rs, "week"), trend: A.trend(rs).direction,
  };
}
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="cần Node.js")
def test_javascript_va_python_cho_cung_ket_qua():
    sample = ROOT / "data" / "sample_metrics.csv"
    result = subprocess.run(
        ["node", "-e", JS, str(ROOT / "app" / "static" / "analytics.js"), str(sample)],
        capture_output=True, text=True, encoding="utf-8", check=True)
    web = json.loads(result.stdout)
    rows = A.load_csv(sample)
    for kind, expected in web.items():
        rs = [r for r in rows if r["metricType"] == kind]
        assert [A.evaluate(r, rs) for r in rs] == expected["codes"], kind
        assert A.trend(rs)["direction"] == expected["trend"], kind
        for mine, theirs in zip(A.aggregate(rs, "week"), expected["weeks"]):
            assert mine["label"] == theirs["label"]
            assert mine["values"] == pytest.approx(theirs["values"])

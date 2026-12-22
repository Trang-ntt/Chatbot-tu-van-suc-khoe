from app.analytics import analyze_series

def test_empty():
    assert analyze_series([])["count"] == 0

def test_upward():
    result=analyze_series([1,2,3,4,5,6])
    assert result["trend"]=="tăng" and result["slope"]>0

def test_downward():
    result=analyze_series([6,5,4,3,2,1])
    assert result["trend"]=="giảm" and result["slope"]<0

def test_zscore_requires_minimum_samples():
    assert analyze_series([1,1,1,1])["outliers"]==[]
    assert 10 in analyze_series([1,1,1,1,1,1,1,1,1,1,20])["outliers"]


from app.analytics import aggregate_records, analyze_metric_records, to_mmol


def _metric(value, at, secondary=None):
    return {"metric": "weight", "value": value, "secondary_value": secondary,
            "unit": "kg", "measured_at": at}


def test_to_mmol_converts_only_mgdl():
    assert to_mmol(90, "mg/dL") == 5
    assert to_mmol(5, "mmol/L") == 5


def test_aggregate_records_by_day_and_month():
    rows = [_metric(50, "2026-12-01T07:00:00"),
            _metric(52, "2026-12-01T19:00:00"),
            _metric(54, "2026-12-02T07:00:00")]
    daily = aggregate_records(rows, "day")
    assert [row["label"] for row in daily] == ["2026-12-01", "2026-12-02"]
    assert daily[0]["values"] == [51]
    assert daily[0]["count"] == 2
    assert aggregate_records(rows, "month")[0]["values"] == [52]


def test_aggregate_records_preserves_secondary_value():
    rows = [_metric(120, "2026-12-01T07:00:00", 80),
            _metric(130, "2026-12-01T19:00:00", 85)]
    assert aggregate_records(rows, "day")[0]["values"] == [125, 82.5]


def test_analyze_metric_records_uses_actual_time_order():
    rows = [_metric(60, "2026-12-03T07:00:00"),
            _metric(50, "2026-12-01T07:00:00"),
            _metric(55, "2026-12-02T07:00:00")]
    result = analyze_metric_records(rows)
    assert result["count"] == 3
    assert result["trend"] == "tăng"
    assert "không phải chẩn đoán" in result["disclaimer"]


def test_aggregate_records_rejects_unknown_period():
    import pytest
    with pytest.raises(ValueError):
        aggregate_records([_metric(50, "2026-12-01T07:00:00")], "year")



def test_analytics_normalizes_mixed_timezone_offsets_before_sorting():
    rows = [
        _metric(30, "2026-12-02T07:00:00+07:00"),
        _metric(10, "2026-12-02T00:00:00+00:00"),
        _metric(20, "2026-12-02T02:00:00+02:00"),
    ]
    result = analyze_metric_records(rows)
    assert result["count"] == 3
    # All three timestamps represent the same instant; stable ordering is safe.
    assert result["slope_per_week"] == 0.0


def test_analytics_treats_legacy_naive_timestamps_as_utc():
    rows = [
        _metric(20, "2026-12-02T01:00:00+01:00"),
        _metric(10, "2026-12-02T00:00:00"),
        _metric(30, "2026-12-02T02:00:00+00:00"),
    ]
    daily = aggregate_records(rows, "day")
    assert len(daily) == 1
    assert daily[0]["count"] == 3
    result = analyze_metric_records(rows)
    assert result["count"] == 3



def test_analytics_rejects_malformed_measurement_timestamp():
    import pytest
    with pytest.raises(ValueError, match="ISO 8601"):
        analyze_metric_records([_metric(10, "not-a-timestamp")])

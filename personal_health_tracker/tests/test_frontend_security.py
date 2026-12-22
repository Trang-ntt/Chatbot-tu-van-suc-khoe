from pathlib import Path


def test_dashboard_escapes_user_controlled_values_before_html_rendering():
    source = (Path(__file__).resolve().parents[1] / "app" / "static" / "index.html").read_text(
        encoding="utf-8"
    )

    assert "esc(x.full_name||'Tài khoản')" in source
    assert "esc(x.measured_at||'')" in source
    assert "esc(x.unit||'')" in source
    assert "esc(x.message||'')" in source

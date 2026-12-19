"""Chạy thử toàn bộ giao diện trên trình duyệt thật.

    pip install playwright && playwright install chromium
    python scripts/browser_smoke.py
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "app" / "static" / "index.html").as_uri()


def check(condition, name):
    print(("ĐẠT  " if condition else "LỖI  ") + name)
    if not condition:
        sys.exit(1)


with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("dialog", lambda d: d.accept())
    # Không phụ thuộc mạng: chặn ảnh và font bên ngoài
    page.route("https://**", lambda route: route.abort())
    page.goto(PAGE)

    # Phân tích triệu chứng
    page.check('.symptoms input[value="cough"]')
    page.check('.symptoms input[value="fever"]')
    page.fill("#age", "25")
    page.select_option("#gender", "nam")
    page.click("#analyzeButton")
    page.wait_for_selector(".disease-result")
    check(True, "phân tích triệu chứng")

    banner = page.locator("#trackerAlertBox")

    # Nhập, sửa, xóa
    page.fill("#bpSystolic", "185")
    page.fill("#bpDiastolic", "112")
    page.fill("#metricNoteInput", "<img src=x onerror=alert(1)>")
    page.click("#saveMetricBtn")
    check("115" in banner.inner_text(), "cảnh báo nguy hiểm")
    check(page.locator("#metricHistoryList img").count() == 0, "ghi chú không chạy được mã HTML")
    page.click("[data-edit]")
    page.fill("#bpSystolic", "118")
    page.fill("#bpDiastolic", "76")
    page.click("#saveMetricBtn")
    check("118/76" in page.inner_text("#metricHistoryList"), "sửa chỉ số")
    page.click("[data-del]")
    check(page.locator("#metricHistoryList .tracker-item").count() == 0, "xóa chỉ số")

    # Nhập file CSV
    page.set_input_files("#csvFile", str(ROOT / "data" / "sample_metrics.csv"))
    page.wait_for_selector("#metricHistoryList .tracker-item")
    check("Đã thêm 150" in banner.inner_text(), "nhập file CSV")
    page.set_input_files("#csvFile", str(ROOT / "data" / "sample_metrics.csv"))
    page.wait_for_function("document.querySelector('#trackerAlertBox').innerText.includes('Đã thêm 0')")
    check(True, "không nhập trùng")
    with page.expect_download():
        page.click("#exportCsv")
    check(True, "xuất file CSV")

    # Xu hướng
    page.select_option("#trendRange", "0")
    for metric in ["blood_pressure", "weight", "blood_glucose", "heart_rate", "sleep"]:
        for period in ["day", "week", "month"]:
            page.select_option("#trendMetric", metric)
            page.select_option("#trendPeriod", period)
            if not page.locator("#trendChart svg .average").count():
                check(False, f"biểu đồ {metric} {period}")
    check(True, "biểu đồ 5 chỉ số theo ngày/tuần/tháng")

    # Ngưỡng và mục tiêu
    page.click('.tracker-tab[data-tracker-tab="tabThresholdConfig"]')
    page.select_option("#thresholdMetricSelect", "blood_glucose")
    page.select_option("#thGlucoseUnit", "mg/dL")
    check(page.input_value("#th_fasting_max") == "101", "đổi đơn vị quy đổi ngưỡng")
    page.fill("#goal0", "95")
    page.click("#thresholdConfigForm button[type=submit]")
    page.select_option("#trendMetric", "blood_glucose")
    check(page.locator("#trendChart svg .goal").count() == 1, "so sánh với mục tiêu")

    page.fill("#ctName", "SpO2")
    page.fill("#ctUnit", "%")
    page.fill("#ctMin", "95")
    page.fill("#ctMax", "100")
    page.click("#customTypeForm button")
    check("SpO2" in page.inner_text("#metricTypeSelect"), "thêm loại chỉ số")

    for width in (1366, 390):
        page.set_viewport_size({"width": width, "height": 844})
        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        check(overflow <= 0, f"không tràn ngang ở {width}px")
    check(not errors, f"không có lỗi JavaScript {errors}")
    browser.close()

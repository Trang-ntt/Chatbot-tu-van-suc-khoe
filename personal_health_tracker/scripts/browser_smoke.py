"""Headless browser smoke test for the integrated single-page application.

Run from the repository root with Playwright and Chromium installed:
    python personal_health_tracker/scripts/browser_smoke.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PORT = "8765"
BASE_URL = f"http://127.0.0.1:{PORT}"


def wait_for_server(process: subprocess.Popen, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    last_error: Exception | None = None
    while time.time() < deadline:
        if process.poll() is not None:
            raise RuntimeError("FastAPI process exited before startup.")
        try:
            with urllib.request.urlopen(BASE_URL + "/api/health", timeout=2) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = exc
        time.sleep(0.25)
    raise RuntimeError(f"FastAPI did not start: {last_error}")


def main() -> None:
    screenshots = Path("/tmp/health-tracker-browser-screenshots")
    screenshots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="health-tracker-browser-") as temp_dir:
        env = os.environ.copy()
        env["DATABASE_PATH"] = str(Path(temp_dir) / "browser-smoke.db")
        env["JWT_SECRET"] = "browser-smoke-secret-key-at-least-32-characters"
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", PORT],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            wait_for_server(process)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                page = browser.new_page()
                page_errors: list[str] = []
                page.on("pageerror", lambda error: page_errors.append(str(error)))
                page.goto(BASE_URL, wait_until="networkidle")
                print("STEP: opened integrated home page", flush=True)
                assert page.get_by_text("HealthTrack", exact=False).count() > 0
                assert not page.locator("#logoutButton").is_visible()
                assert page.locator("#guestSymptoms").is_visible()
                assert not page.locator("#login").is_visible()
                page.wait_for_timeout(350)
                page.screenshot(path=str(screenshots / "01-trang-ban-dau.png"), full_page=True)

                # Guest symptom analysis must work before login.
                page.get_by_role("button", name="Phân tích triệu chứng").click()
                print("STEP: opened guest symptom analysis", flush=True)
                assert page.locator("#guestSymptoms").is_visible()
                page.wait_for_timeout(350)
                page.screenshot(path=str(screenshots / "02-phan-tich-khach.png"), full_page=True)
                page.locator("#guestAge").fill("23")
                page.locator("#guestSex").select_option("nu")
                page.get_by_role("button", name="Bắt đầu", exact=True).click()
                page.wait_for_function(
                    "() => document.querySelector('#guestChatLog').innerText.trim().length > 0",
                    timeout=10000,
                )
                print("STEP: guest analysis session started", flush=True)
                page.locator("#guestChatText").fill("Tôi bị sốt, ho và đau họng")
                page.locator("#guestSymptoms").get_by_role("button", name="Gửi tin nhắn").click()
                page.wait_for_function(
                    "() => document.querySelectorAll('#guestChatLog .chat-line').length >= 2",
                    timeout=15000,
                )
                # Follow-up explanations must stay collapsed and must not push the question away.
                for detail in page.locator("#guestChatLog details.chat-details").all():
                    assert not detail.locator(".chat-details-body").is_visible()
                assert "Bối cảnh số đo đã lưu" not in page.locator("#guestChatLog").inner_text()
                bot_lines = page.locator("#guestChatLog .chat-line.bot")
                if bot_lines.count():
                    assert bot_lines.last.is_visible()
                print("STEP: guest reply is concise; long rationale is collapsed", flush=True)

                # Sign in and verify each user navigation target is actually visible.
                page.locator("#mainNav").get_by_role("button", name="Đăng nhập").click()
                page.wait_for_timeout(350)
                assert page.locator("#login").is_visible()
                page.screenshot(path=str(screenshots / "03-form-dang-nhap.png"), full_page=True)
                print("STEP: opened login form", flush=True)
                page.locator("#username").fill("user_demo")
                page.locator("#password").fill("UserDemo!2026")
                page.locator("#login").get_by_role("button", name="Đăng nhập").click()
                page.wait_for_selector("#workspace", state="visible", timeout=10000)
                print("STEP: user login completed", flush=True)
                assert page.locator("#logoutButton").is_visible()
                page.wait_for_timeout(350)
                page.screenshot(path=str(screenshots / "04-tong-quan-nguoi-dung.png"), full_page=True)
                targets = {
                    "Tổng quan": "workspace",
                    "Hồ sơ cá nhân": "profile",
                    "Nhập chỉ số": "metrics",
                    "Xu hướng": "trends",
                    "Chatbot cá nhân": "personalAssistant",
                    "Phân tích triệu chứng": "guestSymptoms",
                    "Đặt lịch khám": "appointments",
                    "Ngưỡng cảnh báo": "thresholds",
                    "Nhắc đo/vận động": "reminders",
                    "Thuốc và nhắc uống": "medications",
                    "Cảnh báo": "alerts",
                    "Báo cáo": "history",
                    "Chia sẻ dữ liệu": "shares",
                }
                for label, target in targets.items():
                    page.get_by_role("button", name=label, exact=True).click()
                    page.locator("#" + target).wait_for(state="visible", timeout=5000)
                    assert page.locator("#" + target).is_visible(), f"Navigation target hidden: {target}"
                    print(f"STEP: navigation ok - {label} -> {target}", flush=True)

                # Return to the personal assistant and verify its authenticated card is visible.
                page.get_by_role("button", name="Chatbot cá nhân", exact=True).click()
                assert page.locator("#personalAssistant").is_visible()
                page.wait_for_timeout(350)
                page.screenshot(path=str(screenshots / "05-chatbot-ca-nhan.png"), full_page=True)
                page.locator("#personalAssistant").get_by_role("button", name="＋ Cuộc trò chuyện mới").click()
                page.wait_for_function(
                    "() => document.querySelector('#personalChatLog').innerText.includes('đã kết nối')",
                    timeout=10000,
                )
                # The connected health context is available on demand, not dumped into the greeting.
                assert page.locator("#personalChatLog details.chat-details").count() == 1
                assert not page.locator("#personalChatLog .chat-details-body").is_visible()
                page.locator("#personalChatText").fill("Xin chào, bạn có thể giúp gì?")
                page.locator("#personalAssistant").get_by_role("button", name="Gửi tin nhắn").click()
                page.wait_for_function(
                    "() => document.querySelector('#personalChatLog').innerText.includes('Chào bạn')",
                    timeout=10000,
                )
                print("STEP: authenticated personal assistant chat and history flow ok", flush=True)

                # Viewer must see only explicitly shared data, never user-only pages.
                page.locator("#logoutButton").click()
                page.wait_for_load_state("networkidle")
                page.locator("#mainNav").get_by_role("button", name="Đăng nhập").click()
                page.locator("#username").fill("viewer_demo")
                page.locator("#password").fill("ViewerDemo!2026")
                page.locator("#login").get_by_role("button", name="Đăng nhập").click()
                page.wait_for_selector("#viewerWorkspace", state="visible", timeout=10000)
                assert not page.locator("#workspace").is_visible()
                assert page.locator("#mainNav").get_by_role("button", name="Dữ liệu được chia sẻ").is_visible()
                assert "Chưa có ai chia sẻ dữ liệu với bạn." in page.locator("#viewerWorkspace").inner_text()
                assert page.locator("#sharedLoadButton").is_disabled()
                page.wait_for_timeout(350)
                page.screenshot(path=str(screenshots / "07-khong-gian-viewer.png"), full_page=True)
                print("STEP: viewer role is isolated to shared-data workspace", flush=True)

                # Admin manages accounts only; no health profile or metric screens.
                page.locator("#logoutButton").click()
                page.wait_for_load_state("networkidle")
                page.locator("#mainNav").get_by_role("button", name="Đăng nhập").click()
                page.locator("#username").fill("admin_demo")
                page.locator("#password").fill("AdminDemo!2026")
                page.locator("#login").get_by_role("button", name="Đăng nhập").click()
                page.wait_for_selector("#adminWorkspace", state="visible", timeout=10000)
                assert not page.locator("#workspace").is_visible()
                assert page.locator("#mainNav").get_by_role("button", name="Quản trị tài khoản").is_visible()
                assert page.locator("#mainNav").get_by_role("button", name="Hồ sơ cá nhân").count() == 0
                assert "Quản trị viên (không chỉnh sửa vai trò)" in page.locator("#adminUsers").inner_text()
                assert page.locator("#adminUsers select").count() == 2
                page.wait_for_timeout(350)
                page.screenshot(path=str(screenshots / "08-khong-gian-admin.png"), full_page=True)
                print("STEP: admin role is limited to account and role management", flush=True)

                assert not page_errors, "Browser JavaScript errors: " + " | ".join(page_errors)
                mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
                mobile.goto(BASE_URL, wait_until="networkidle")
                mobile.wait_for_timeout(350)
                mobile.screenshot(path=str(screenshots / "06-giao-dien-di-dong.png"), full_page=True)
                dimensions = mobile.locator("body").evaluate("(element) => ({scrollWidth: element.scrollWidth, clientWidth: element.clientWidth})")
                assert dimensions["scrollWidth"] <= dimensions["clientWidth"], f"Mobile layout overflows horizontally: {dimensions}"
                print("STEP: mobile viewport 390px has no horizontal page overflow", flush=True)
                browser.close()
                print("Browser smoke test passed: guest analysis, user/viewer/admin roles, 13 user navigation targets, and mobile viewport.")
                print("SCREENSHOTS: " + str(screenshots), flush=True)
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    main()

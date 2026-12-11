from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from database import init_db
from routers.auth import router as auth_router
from routers.accounts import router as account_router
from routers.admin import router as admin_router
from routers.appointments import router as appointments_router
from routers.medicines import router as medicines_router
from routers.notifications import router as notifications_router
from routers.reports import router as reports_router
from routers.sharing import init_shares_table, router as sharing_router
from routers.symptoms import router as symptoms_router

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="HealthBot - Theo dõi sức khỏe cá nhân",
    description="API tài khoản, phân quyền, chia sẻ dữ liệu và báo cáo sức khỏe.",
    version="1.0.0",
)


@app.on_event("startup")
def startup():
    init_db()
    init_shares_table()


@app.get("/", response_class=HTMLResponse, tags=["Home"])
def home():
    return """
    <!doctype html>
    <html lang="vi">
    <head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>HealthBot</title>
    <style>
      body{font-family:Arial,sans-serif;background:#f3f8fc;color:#183b56;margin:0;padding:40px}
      main{max-width:760px;margin:auto;background:white;padding:32px;border-radius:18px;box-shadow:0 8px 30px #183b5618}
      a{color:#087e8b}li{margin:10px 0}
    </style></head>
    <body><main><h1>HealthBot</h1><p>Hệ thống theo dõi sức khỏe cá nhân.</p>
    <ul><li><a href="/docs">Tài liệu API (Swagger)</a></li>
    <li><a href="/static/medications.html">Quản lý thuốc</a></li>
    <li><a href="/static/symptoms.html">Theo dõi triệu chứng</a></li></ul></main></body></html>
    """


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

for api_router in (
    auth_router,
    account_router,
    admin_router,
    appointments_router,
    medicines_router,
    notifications_router,
    reports_router,
    sharing_router,
    symptoms_router,
):
    app.include_router(api_router)

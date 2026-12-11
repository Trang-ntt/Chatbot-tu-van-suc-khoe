import datetime as dt
import os

import jwt
from fastapi import HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from database import query

JWT_SECRET = os.getenv("JWT_SECRET", "change-this-secret-key-to-at-least-32-chars")
JWT_ALGORITHM = "HS256"
bearer_scheme = HTTPBearer(auto_error=False)


def make_token(user):
    expires_at = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)
    payload = {
        "sub": str(user["UserId"]),
        "role": user.get("Role", "user"),
        "exp": expires_at,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def public_user(user):
    return {
        "UserId": user["UserId"],
        "FullName": user["FullName"],
        "Email": user["Email"],
        "Phone": user.get("Phone"),
        "Role": user["Role"],
    }


def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
):
    if not credentials or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Vui lòng đăng nhập")

    try:
        payload = jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
        )
        user_id = int(payload.get("sub", ""))
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Token không hợp lệ hoặc đã hết hạn")

    try:
        user = query(
            "SELECT * FROM Users WHERE UserId = ?",
            (user_id,),
            one=True,
        )
    except Exception:
        raise HTTPException(status_code=500, detail="Không thể truy cập cơ sở dữ liệu")

    if not user or not user.get("IsActive", 1):
        raise HTTPException(status_code=403, detail="Tài khoản không tồn tại hoặc đã bị khóa")

    # Viewer là tài khoản chỉ đọc. Quyền được kiểm tra từ DB ở mỗi request,
    # không tin role được nhúng trong JWT cũ.
    if user.get("Role") == "viewer" and request.method not in ("GET", "HEAD", "OPTIONS"):
        raise HTTPException(status_code=403, detail="Tài khoản viewer chỉ được xem dữ liệu đã chia sẻ")

    return user

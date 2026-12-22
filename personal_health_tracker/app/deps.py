"""Shared authentication dependencies for API routers (avoids circular imports)."""
import os
from typing import Optional
from dotenv import load_dotenv
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

load_dotenv()

_DEVELOPMENT_SECRET = "local-development-secret-not-for-deployment"


def validate_jwt_secret(secret: str, app_env: str = "development") -> str:
    """Validate JWT signing configuration; production must never use a demo secret."""
    if len(secret) < 32:
        raise RuntimeError("JWT_SECRET must contain at least 32 characters.")
    if app_env.strip().lower() in {"production", "prod"}:
        if secret == _DEVELOPMENT_SECRET or secret.startswith(("replace-with-", "thay-bang-")):
            raise RuntimeError(
                "Production requires a unique JWT_SECRET; replace the example/default secret."
            )
    return secret


APP_ENV = os.getenv("APP_ENV", "development")
SECRET = validate_jwt_secret(
    os.getenv("JWT_SECRET", _DEVELOPMENT_SECRET),
    APP_ENV,
)

security = HTTPBearer(auto_error=False)

def current_user(c: Optional[HTTPAuthorizationCredentials] = Depends(security)):
    if c is None:
        raise HTTPException(401, 'Thiếu thông tin xác thực.')
    try:
        payload = jwt.decode(c.credentials, SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Token không hợp lệ.")
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdecimal():
        raise HTTPException(401, "Token không hợp lệ.")
    # Import locally to keep the dependency module independent of app startup.
    from .db import connect
    with connect() as db:
        user = db.execute(
            "SELECT id,username,role,active,email,token_version FROM users WHERE id=?",
            (subject,)
        ).fetchone()
    if not user or not user["active"]:
        raise HTTPException(401, "Tài khoản không hoạt động.")
    if payload.get("ver", 0) != user["token_version"]:
        raise HTTPException(401, "Phiên đăng nhập đã hết hiệu lực.")
    return dict(user)


def only_user(user=Depends(current_user)):
    if user["role"] != "user":
        raise HTTPException(403, "Chức năng dành cho người dùng.")
    return user

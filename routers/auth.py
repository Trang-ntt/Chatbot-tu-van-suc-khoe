from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
import bcrypt

from database import query, execute
from auth import make_token, public_user, current_user

router = APIRouter(prefix="/api", tags=["Auth"])


class RegisterBody(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class LoginBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


@router.post("/register", status_code=201)
def register(body: RegisterBody):
    full_name = body.full_name.strip()
    if not full_name:
        raise HTTPException(status_code=400, detail="Họ tên không được để trống")
    email = str(body.email).strip().lower()
    if len(body.password.encode("utf-8")) > 72:
        raise HTTPException(status_code=400, detail="Mật khẩu không được vượt quá 72 byte")

    if query("SELECT UserId FROM Users WHERE Email = ?", (email,), one=True):
        raise HTTPException(status_code=409, detail="Email đã được đăng ký")

    password_hash = bcrypt.hashpw(body.password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    try:
        user_id = execute(
            """INSERT INTO Users
               (Username, PasswordHash, FullName, Email, Role, IsActive)
               VALUES (?, ?, ?, ?, 'user', 1)""",
            (email, password_hash, full_name, email),
        )
    except Exception:
        raise HTTPException(status_code=409, detail="Không thể tạo tài khoản. Email có thể đã tồn tại.")
    return {"message": "Đăng ký thành công", "UserId": user_id}


@router.post("/login")
def login(body: LoginBody):
    email = str(body.email).strip().lower()
    user = query("SELECT * FROM Users WHERE Email = ?", (email,), one=True)
    if not user or not user.get("IsActive", 1):
        raise HTTPException(status_code=401, detail="Email hoặc mật khẩu không đúng")
    try:
        password_hash = user.get("PasswordHash") or ""
        valid = bcrypt.checkpw(body.password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        valid = False
    if not valid:
        raise HTTPException(status_code=401, detail="Email hoặc mật khẩu không đúng")

    execute("UPDATE Users SET LastLoginAt = CURRENT_TIMESTAMP WHERE UserId = ?", (user["UserId"],))
    user = query("SELECT * FROM Users WHERE UserId = ?", (user["UserId"],), one=True)
    return {"access_token": make_token(user), "token_type": "bearer", "user": public_user(user)}


@router.get("/me")
def get_me(user=Depends(current_user)):
    return public_user(user)


@router.post("/logout")
def logout():
    # JWT hiện là stateless: client cần xóa access_token khỏi bộ nhớ/local storage.
    return {"message": "Đã đăng xuất. Vui lòng xóa access_token ở phía trình duyệt."}

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
import bcrypt

from auth import current_user
from database import execute

router = APIRouter(prefix="/api/account", tags=["Account"])


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)


class PasswordUpdate(BaseModel):
    current_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=8, max_length=72)


class AccountDelete(BaseModel):
    password: str = Field(min_length=1, max_length=72)


@router.patch("/me")
def update_profile(body: ProfileUpdate, user=Depends(current_user)):
    changes = []
    values = []
    if body.full_name is not None:
        full_name = body.full_name.strip()
        if not full_name:
            raise HTTPException(status_code=400, detail="Họ tên không được để trống")
        changes.append("FullName = ?")
        values.append(full_name)
    if body.phone is not None:
        changes.append("Phone = ?")
        values.append(body.phone.strip() or None)
    if not changes:
        raise HTTPException(status_code=400, detail="Không có thông tin cần cập nhật")
    values.append(user["UserId"])
    execute(f"UPDATE Users SET {', '.join(changes)} WHERE UserId = ?", tuple(values))
    return {"message": "Đã cập nhật hồ sơ cá nhân"}


@router.patch("/password")
def change_password(body: PasswordUpdate, user=Depends(current_user)):
    if len(body.new_password.encode("utf-8")) > 72:
        raise HTTPException(status_code=400, detail="Mật khẩu mới không được vượt quá 72 byte")
    stored = user.get("PasswordHash") or ""
    try:
        valid = bcrypt.checkpw(body.current_password.encode("utf-8"), stored.encode("utf-8"))
    except (ValueError, TypeError):
        valid = False
    if not valid:
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không đúng")
    hashed = bcrypt.hashpw(body.new_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    execute("UPDATE Users SET PasswordHash = ? WHERE UserId = ?", (hashed, user["UserId"]))
    return {"message": "Đã đổi mật khẩu. Hãy đăng nhập lại trên các thiết bị khác."}


@router.delete("/me")
def delete_account(body: AccountDelete, user=Depends(current_user)):
    stored = user.get("PasswordHash") or ""
    try:
        valid = bcrypt.checkpw(body.password.encode("utf-8"), stored.encode("utf-8"))
    except (ValueError, TypeError):
        valid = False
    if not valid:
        raise HTTPException(status_code=400, detail="Mật khẩu không đúng")
    if user.get("Role") == "admin":
        admins = __import__("database").query(
            "SELECT COUNT(*) AS total FROM Users WHERE Role = 'admin' AND IsActive = 1",
            one=True,
        )
        if admins and admins.get("total", 0) <= 1:
            raise HTTPException(status_code=400, detail="Không thể xóa quản trị viên cuối cùng")
    execute("DELETE FROM Users WHERE UserId = ?", (user["UserId"],))
    return {"message": "Đã xóa tài khoản và dữ liệu gắn với tài khoản"}

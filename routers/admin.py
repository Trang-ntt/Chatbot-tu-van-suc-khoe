from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from auth import current_user
from database import query, execute

router = APIRouter(prefix="/api/admin", tags=["Admin"])


def admin_only(user=Depends(current_user)):
    if user.get("Role") != "admin":
        raise HTTPException(status_code=403, detail="Chỉ quản trị viên được truy cập")
    return user


@router.get("/stats")
def stats(_=Depends(admin_only)):
    return query(
        """SELECT COUNT(*) AS total,
                  SUM(CASE WHEN IsActive = 1 THEN 1 ELSE 0 END) AS active,
                  SUM(CASE WHEN Role = 'admin' THEN 1 ELSE 0 END) AS admins,
                  SUM(CASE WHEN Role = 'viewer' THEN 1 ELSE 0 END) AS viewers
           FROM Users""",
        one=True,
    )


@router.get("/users")
def list_users(search: str = "", _=Depends(admin_only)):
    like = f"%{search.strip()}%"
    # Chỉ hiển thị thông tin quản lý tài khoản; không trả về hồ sơ sức khỏe.
    return query(
        """SELECT UserId, FullName, Email, Role, IsActive, CreatedAt, LastLoginAt
           FROM Users
           WHERE FullName LIKE ? OR Email LIKE ?
           ORDER BY CreatedAt DESC""",
        (like, like),
    )


class UserPatch(BaseModel):
    role: str | None = None
    is_active: bool | None = None


@router.patch("/users/{user_id}")
def patch_user(user_id: int, body: UserPatch, admin_user=Depends(admin_only)):
    if user_id == admin_user["UserId"]:
        raise HTTPException(status_code=400, detail="Không thể tự đổi quyền hoặc khóa chính mình")
    target = query("SELECT UserId, Role, IsActive FROM Users WHERE UserId = ?", (user_id,), one=True)
    if not target:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
    if body.role is None and body.is_active is None:
        raise HTTPException(status_code=400, detail="Không có thông tin cần cập nhật")
    if body.role is not None:
        if body.role not in ("admin", "user", "viewer"):
            raise HTTPException(status_code=400, detail="Vai trò chỉ gồm admin, user hoặc viewer")
        if target["Role"] == "admin" and body.role != "admin":
            count = query("SELECT COUNT(*) AS total FROM Users WHERE Role = 'admin' AND IsActive = 1", one=True)
            if count and count.get("total", 0) <= 1:
                raise HTTPException(status_code=400, detail="Không thể hạ quyền quản trị viên cuối cùng")
        execute("UPDATE Users SET Role = ? WHERE UserId = ?", (body.role, user_id))
    if body.is_active is not None:
        if not body.is_active and target["Role"] == "admin":
            count = query("SELECT COUNT(*) AS total FROM Users WHERE Role = 'admin' AND IsActive = 1", one=True)
            if count and count.get("total", 0) <= 1:
                raise HTTPException(status_code=400, detail="Không thể khóa quản trị viên cuối cùng")
        execute("UPDATE Users SET IsActive = ? WHERE UserId = ?", (int(body.is_active), user_id))
    return {"message": "Đã cập nhật tài khoản"}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, admin_user=Depends(admin_only)):
    if user_id == admin_user["UserId"]:
        raise HTTPException(status_code=400, detail="Không thể tự xóa tài khoản đang đăng nhập")
    target = query("SELECT UserId, Role FROM Users WHERE UserId = ?", (user_id,), one=True)
    if not target:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
    if target["Role"] == "admin":
        count = query("SELECT COUNT(*) AS total FROM Users WHERE Role = 'admin' AND IsActive = 1", one=True)
        if count and count.get("total", 0) <= 1:
            raise HTTPException(status_code=400, detail="Không thể xóa quản trị viên cuối cùng")
    execute("DELETE FROM Users WHERE UserId = ?", (user_id,))
    return {"message": "Đã xóa tài khoản"}

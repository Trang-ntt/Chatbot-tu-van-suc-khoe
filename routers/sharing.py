from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from database import get_conn, query, execute
from auth import current_user

router = APIRouter(prefix="/api/shares", tags=["Data sharing"])


def init_shares_table():
    conn = get_conn()
    try:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS DataShares (
                ShareId INTEGER PRIMARY KEY AUTOINCREMENT,
                OwnerUserId INTEGER NOT NULL,
                ViewerUserId INTEGER NOT NULL,
                CreatedAt TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                RevokedAt TEXT,
                FOREIGN KEY (OwnerUserId) REFERENCES Users(UserId) ON DELETE CASCADE,
                FOREIGN KEY (ViewerUserId) REFERENCES Users(UserId) ON DELETE CASCADE,
                UNIQUE (OwnerUserId, ViewerUserId)
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_shares_viewer ON DataShares(ViewerUserId, RevokedAt)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_shares_owner ON DataShares(OwnerUserId, RevokedAt)")
        conn.commit()
    finally:
        conn.close()


class ShareRequest(BaseModel):
    viewer_email: EmailStr


def require_active_share(owner_id: int, viewer_id: int):
    share = query(
        """SELECT ShareId FROM DataShares
           WHERE OwnerUserId = ? AND ViewerUserId = ? AND RevokedAt IS NULL""",
        (owner_id, viewer_id),
        one=True,
    )
    if not share:
        raise HTTPException(status_code=403, detail="Chủ tài khoản chưa cấp quyền chia sẻ dữ liệu")
    return share


@router.post("", status_code=201)
def create_share(body: ShareRequest, owner=Depends(current_user)):
    if owner.get("Role") == "viewer":
        raise HTTPException(status_code=403, detail="Tài khoản viewer không thể chia sẻ dữ liệu")
    email = str(body.viewer_email).strip().lower()
    viewer = query(
        "SELECT UserId, Role, IsActive FROM Users WHERE lower(Email) = ?",
        (email,),
        one=True,
    )
    if not viewer or not viewer.get("IsActive", 1):
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản nhận chia sẻ đang hoạt động")
    if viewer["UserId"] == owner["UserId"]:
        raise HTTPException(status_code=400, detail="Không thể chia sẻ dữ liệu cho chính mình")
    if viewer.get("Role") != "viewer":
        raise HTTPException(status_code=400, detail="Người nhận cần có vai trò viewer")
    existing = query(
        "SELECT ShareId, RevokedAt FROM DataShares WHERE OwnerUserId = ? AND ViewerUserId = ?",
        (owner["UserId"], viewer["UserId"]),
        one=True,
    )
    if existing and existing.get("RevokedAt") is None:
        raise HTTPException(status_code=409, detail="Quyền chia sẻ đang còn hiệu lực")
    if existing:
        execute(
            "UPDATE DataShares SET CreatedAt = CURRENT_TIMESTAMP, RevokedAt = NULL WHERE ShareId = ?",
            (existing["ShareId"],),
        )
        share_id = existing["ShareId"]
    else:
        share_id = execute(
            "INSERT INTO DataShares (OwnerUserId, ViewerUserId) VALUES (?, ?)",
            (owner["UserId"], viewer["UserId"]),
        )
    return {"message": "Đã cấp quyền xem dữ liệu", "share_id": share_id}


@router.get("/outgoing")
def outgoing_shares(owner=Depends(current_user)):
    return query(
        """SELECT s.ShareId, s.CreatedAt, s.RevokedAt,
                  u.UserId AS ViewerUserId, u.FullName AS ViewerName, u.Email AS ViewerEmail
           FROM DataShares s JOIN Users u ON u.UserId = s.ViewerUserId
           WHERE s.OwnerUserId = ? ORDER BY s.CreatedAt DESC""",
        (owner["UserId"],),
    )


@router.get("/incoming")
def incoming_shares(viewer=Depends(current_user)):
    return query(
        """SELECT s.ShareId, s.CreatedAt, u.UserId AS OwnerUserId,
                  u.FullName AS OwnerName, u.Email AS OwnerEmail
           FROM DataShares s JOIN Users u ON u.UserId = s.OwnerUserId
           WHERE s.ViewerUserId = ? AND s.RevokedAt IS NULL
           ORDER BY s.CreatedAt DESC""",
        (viewer["UserId"],),
    )


@router.delete("/{share_id}")
def revoke_share(share_id: int, owner=Depends(current_user)):
    share = query(
        "SELECT ShareId FROM DataShares WHERE ShareId = ? AND OwnerUserId = ? AND RevokedAt IS NULL",
        (share_id, owner["UserId"]),
        one=True,
    )
    if not share:
        raise HTTPException(status_code=404, detail="Không tìm thấy quyền chia sẻ đang hoạt động")
    execute("UPDATE DataShares SET RevokedAt = CURRENT_TIMESTAMP WHERE ShareId = ?", (share_id,))
    return {"message": "Đã thu hồi quyền chia sẻ"}


@router.get("/data/{owner_id}")
def view_shared_data(owner_id: int, viewer=Depends(current_user)):
    if owner_id == viewer["UserId"]:
        raise HTTPException(status_code=400, detail="Hãy dùng các API dữ liệu cá nhân để xem dữ liệu của mình")
    require_active_share(owner_id, viewer["UserId"])
    owner = query(
        "SELECT UserId, FullName FROM Users WHERE UserId = ? AND IsActive = 1",
        (owner_id,),
        one=True,
    )
    if not owner:
        raise HTTPException(status_code=404, detail="Tài khoản chia sẻ không còn hoạt động")

    # Chỉ trả về các nhóm dữ liệu đã định nghĩa trong phạm vi đồng ý chia sẻ.
    return {
        "owner": owner,
        "symptoms": query(
            "SELECT SymptomId, SymptomName, Description, Severity, CreatedAt FROM Symptoms WHERE UserId = ? ORDER BY CreatedAt DESC",
            (owner_id,),
        ),
        "symptom_checks": query(
            "SELECT CheckId, SymptomText, Severity, DaysSince, ResultJson, CreatedAt FROM SymptomChecks WHERE UserId = ? ORDER BY CreatedAt DESC",
            (owner_id,),
        ),
        "medications": query(
            "SELECT MedId, DrugName, Dosage, TimesPerDay, StartDate, EndDate, Note, IsActive FROM Medications WHERE UserId = ? ORDER BY MedId DESC",
            (owner_id,),
        ),
        "appointments": query(
            "SELECT ApptId, DoctorName, Location, ApptTime, Content, Note, Status, CreatedAt FROM Appointments WHERE UserId = ? ORDER BY ApptTime DESC",
            (owner_id,),
        ),
    }

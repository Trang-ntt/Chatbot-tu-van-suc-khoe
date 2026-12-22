from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
import os, io, csv, math, re, time
import bcrypt, jwt
from dotenv import load_dotenv
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from openpyxl import Workbook
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from .db import connect, init_db
from . import db as DB_FILE
from .analytics import analyze_series
from .seed_demo import seed
from .deps import current_user, only_user
from .reminder_scheduler import start_reminder_scheduler, stop_reminder_scheduler

load_dotenv()
SECRET=os.getenv("JWT_SECRET","local-development-secret-not-for-deployment")
TOKEN_EXPIRE_MINUTES=max(5,int(os.getenv("TOKEN_EXPIRE_MINUTES","720")))
if len(SECRET)<32: raise RuntimeError("JWT_SECRET must contain at least 32 characters.")
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_enabled = os.getenv("SEED_DEMO_DATA", "0").strip().lower() in {
        "1", "true", "yes", "on"
    }
    if seed_enabled:
        seed()
    start_reminder_scheduler()
    try:
        yield
    finally:
        stop_reminder_scheduler()

app = FastAPI(
    title="Personal Health Tracker",
    description="Dữ liệu giả lập; không chẩn đoán.",
    lifespan=lifespan
)

METRICS={"blood_pressure","weight","glucose","heart_rate","sleep"}

class Credentials(BaseModel):
    username:str=Field(min_length=3,max_length=40)
    password:str=Field(min_length=8,max_length=100)
class Profile(BaseModel):
    full_name:str=Field(default="",max_length=160)
    birth_date:str=Field(default="",max_length=10)
    sex:str=Field(default="",max_length=40)
    height_cm:float|None=Field(default=None,gt=0,le=250)
    medical_history:str=Field(default="",max_length=5000)
    health_goals:str=Field(default="",max_length=2000)
class Measurement(BaseModel):
    metric:str
    value:float=Field(gt=0)
    secondary_value:float|None=Field(default=None,gt=0)
    unit:str=Field(min_length=1,max_length=20)
    measured_at:str
    note:str=Field(default="",max_length=500)
class Limit(BaseModel):
    metric:str
    min_value:float|None=None
    max_value:float|None=None
    min_secondary:float|None=None
    max_secondary:float|None=None
    sudden_change_pct:float=Field(default=20,gt=0,le=1000)
    source_name:str=Field(min_length=2,max_length=120)
    source_url:str=Field(min_length=8,max_length=500)
    context:str=Field(default="",max_length=500)
class Goal(BaseModel):
    metric:str
    target_value:float=Field(gt=0)
    unit:str=""

class Reminder(BaseModel):
    reminder_type:str
    title:str=Field(min_length=1,max_length=160)
    due_at:str
    repeat_rule:str="none"
class ShareRequest(BaseModel):
    viewer_username:str
    scope:str="metrics"
    consent:bool=False

class ShareUpdate(BaseModel):
    scope:str
    expires_at:str|None=None
class PasswordChange(BaseModel):
    current_password:str=Field(min_length=8,max_length=100)
    new_password:str=Field(min_length=8,max_length=100)
class AccountUpdate(BaseModel):
    email:str=Field(default="",max_length=254)

class RoleUpdate(BaseModel):
    role:str
class DeleteAccountRequest(BaseModel):
    password:str=Field(min_length=8,max_length=100)

@app.get("/api/health")
def health(): return {"status":"ok","database":"SQLite","demo_data_only":True}

@app.post("/api/auth/register")
def register(x:Credentials):
    with connect() as db:
        if db.execute("SELECT id FROM users WHERE username=?",(x.username,)).fetchone(): raise HTTPException(409,"Tên đăng nhập đã tồn tại.")
        cur=db.execute("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",(x.username,bcrypt.hashpw(x.password.encode(),bcrypt.gensalt()).decode(),"user"))
        db.execute("INSERT INTO profiles(user_id) VALUES(?)",(cur.lastrowid,))
    return {"message":"Đăng ký thành công."}

# Chặn dò mật khẩu: tối đa 10 lần sai trong 5 phút cho mỗi tài khoản (bộ nhớ của một tiến trình).
FAILED_LOGINS:dict={}
LOGIN_LIMIT,LOGIN_WINDOW=10,300

@app.post("/api/auth/login")
def login(x:Credentials):
    key=(str(DB_FILE.DB_PATH),x.username); now=time.monotonic()
    recent=[t for t in FAILED_LOGINS.get(key,[]) if now-t<LOGIN_WINDOW]
    if len(recent)>=LOGIN_LIMIT: raise HTTPException(429,"Đăng nhập sai quá nhiều lần. Hãy thử lại sau 5 phút.")
    with connect() as db: u=db.execute("SELECT * FROM users WHERE username=? AND active=1",(x.username,)).fetchone()
    if not u or not bcrypt.checkpw(x.password.encode(),u["password_hash"].encode()):
        FAILED_LOGINS[key]=recent+[now]; raise HTTPException(401,"Sai tài khoản hoặc mật khẩu.")
    FAILED_LOGINS.pop(key,None)
    token=jwt.encode({"sub":str(u["id"]),"ver":u["token_version"],"exp":datetime.now(timezone.utc)+timedelta(minutes=TOKEN_EXPIRE_MINUTES)},SECRET,algorithm="HS256")
    return {"access_token":token,"token_type":"bearer","role":u["role"],"username":u["username"]}

@app.get("/api/me")
def me(u=Depends(current_user)): return {k:u[k] for k in ("id","username","role","email")}

@app.put("/api/account")
def update_account(x:AccountUpdate,u=Depends(current_user)):
    email=x.email.strip()
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email): raise HTTPException(400,"Email không hợp lệ.")
    with connect() as db: db.execute("UPDATE users SET email=? WHERE id=?",(email,u["id"]))
    return {"message":"Đã cập nhật tài khoản."}

@app.put("/api/account/password")
def change_password(x:PasswordChange,u=Depends(current_user)):
    with connect() as db:
        row=db.execute("SELECT password_hash FROM users WHERE id=?",(u["id"],)).fetchone()
        if not bcrypt.checkpw(x.current_password.encode(),row["password_hash"].encode()):
            raise HTTPException(400,"Mật khẩu hiện tại không đúng.")
        db.execute("UPDATE users SET password_hash=?,token_version=token_version+1 WHERE id=?",(bcrypt.hashpw(x.new_password.encode(),bcrypt.gensalt()).decode(),u["id"]))
    return {"message":"Đã đổi mật khẩu. Hãy đăng nhập lại."}

@app.delete("/api/account")
def delete_account(x:DeleteAccountRequest,u=Depends(only_user)):
    """Permanently delete the authenticated user's account and owned data."""
    with connect() as db:
        account=db.execute("SELECT password_hash FROM users WHERE id=? AND active=1",(u["id"],)).fetchone()
        if not account or not bcrypt.checkpw(x.password.encode(),account["password_hash"].encode()):
            raise HTTPException(401,"Mật khẩu xác nhận không chính xác.")
        db.execute("DELETE FROM users WHERE id=?",(u["id"],))
    return {"message":"Tài khoản và dữ liệu cá nhân liên quan đã được xóa."}



@app.get("/api/admin/users")
def users(u=Depends(current_user)):
    if u["role"]!="admin": raise HTTPException(403,"Chỉ admin.")
    with connect() as db: return [dict(r) for r in db.execute("SELECT id,username,role,active FROM users").fetchall()]

@app.put("/api/admin/users/{user_id}/role")
def update_user_role(user_id:int,x:RoleUpdate,u=Depends(current_user)):
    if u["role"]!="admin": raise HTTPException(403,"Chỉ admin được phân quyền.")
    if x.role not in {"user","viewer"}: raise HTTPException(400,"Admin chỉ được gán vai trò user hoặc viewer.")
    with connect() as db:
        cur=db.execute("UPDATE users SET role=? WHERE id=?",(x.role,user_id))
        if not cur.rowcount: raise HTTPException(404,"Không tìm thấy tài khoản.")
    return {"message":"Đã cập nhật vai trò."}

@app.get("/api/profile")
def get_profile(u=Depends(only_user)):
    with connect() as db: r=db.execute("SELECT * FROM profiles WHERE user_id=?",(u["id"],)).fetchone()
    result=dict(r) if r else {}
    result["age"] = None
    if result.get("birth_date"):
        try:
            born=date.fromisoformat(result["birth_date"])
            today=date.today()
            result["age"]=today.year-born.year-((today.month,today.day)<(born.month,born.day))
        except ValueError:
            result["age"]=None
    return result

@app.delete("/api/profile")
def clear_profile(u=Depends(only_user)):
    """Xóa thông tin hồ sơ, giữ tài khoản và số đo."""
    with connect() as db:
        db.execute("UPDATE profiles SET full_name='',birth_date='',sex='',height_cm=NULL,medical_history='',health_goals='' WHERE user_id=?",(u["id"],))
    return {"message":"Đã xóa thông tin hồ sơ."}

@app.put("/api/profile")
def put_profile(x:Profile,u=Depends(only_user)):
    if x.sex not in {"","Nam","Nữ","Khác","Không muốn trả lời"}: raise HTTPException(400,"Giới tính không hợp lệ.")
    if x.birth_date:
        try:
            born=date.fromisoformat(x.birth_date)
            if born.isoformat()!=x.birth_date: raise ValueError()
            if born>date.today(): raise HTTPException(400,"Ngày sinh không thể ở tương lai.")
        except ValueError: raise HTTPException(400,"Ngày sinh phải theo định dạng YYYY-MM-DD.")
    with connect() as db:
        db.execute("""INSERT INTO profiles VALUES(?,?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
        full_name=excluded.full_name,birth_date=excluded.birth_date,sex=excluded.sex,height_cm=excluded.height_cm,
        medical_history=excluded.medical_history,health_goals=excluded.health_goals""",
        (u["id"],x.full_name,x.birth_date,x.sex,x.height_cm,x.medical_history,x.health_goals))
    return {"message":"Đã lưu hồ sơ."}

@app.get("/api/metrics")
def metrics(metric:str|None=None,u=Depends(only_user)):
    with connect() as db:
        sql="SELECT * FROM metrics WHERE user_id=?"; args=[u["id"]]
        if metric:
            if metric not in METRICS: raise HTTPException(400,"Loại chỉ số không hợp lệ.")
            sql+=" AND metric=?";args.append(metric)
        return [dict(r) for r in db.execute(sql+" ORDER BY measured_at DESC",args).fetchall()]

def store_measurement(db,user_id,metric,value,secondary_value,unit,measured_at,note):
    cur=db.execute("INSERT INTO metrics(user_id,metric,value,secondary_value,unit,measured_at,note) VALUES(?,?,?,?,?,?,?)",(user_id,metric,value,secondary_value,unit,measured_at,note))
    metric_id=cur.lastrowid
    evaluate_alerts(db,user_id,metric_id,metric,value,secondary_value,measured_at)
    return metric_id

def evaluate_alerts(db,user_id,metric_id,metric,value,secondary_value,measured_at):
    limit_row=db.execute("SELECT * FROM thresholds WHERE user_id=? AND metric=?",(user_id,metric)).fetchone()
    primary_out=bool(limit_row and ((limit_row["min_value"] is not None and value<limit_row["min_value"]) or (limit_row["max_value"] is not None and value>limit_row["max_value"])))
    secondary_out=bool(limit_row and secondary_value is not None and ((limit_row["min_secondary"] is not None and secondary_value<limit_row["min_secondary"]) or (limit_row["max_secondary"] is not None and secondary_value>limit_row["max_secondary"])))
    if primary_out or secondary_out:
        label="tâm thu/tâm trương" if metric=="blood_pressure" else metric
        db.execute("INSERT INTO alerts(user_id,metric,metric_id,alert_type,message,severity) VALUES(?,?,?,?,?,?)",(user_id,metric,metric_id,"threshold",f"Giá trị {label} vượt ngưỡng bạn đã cấu hình. Đo lại đúng cách; nếu có dấu hiệu nghiêm trọng, hãy liên hệ cơ sở y tế/cấp cứu.","warning"))
    # Compare against the immediately preceding measurement in event time.
    # This matters when users import historical CSV records out of order.
    prev=db.execute(
        "SELECT value,secondary_value FROM metrics "
        "WHERE user_id=? AND metric=? AND id<>? "
        "AND (julianday(measured_at) < julianday(?) "
        "OR (julianday(measured_at) = julianday(?) AND id < ?)) "
        "ORDER BY julianday(measured_at) DESC,id DESC LIMIT 1",
        (user_id,metric,metric_id,measured_at,measured_at,metric_id)
    ).fetchone()
    pct=limit_row["sudden_change_pct"] if limit_row else 20
    changed=bool(prev and prev["value"] not in (None,0) and abs(value-prev["value"])/abs(prev["value"])*100>=pct)
    if metric=="blood_pressure" and prev and secondary_value and prev["secondary_value"] not in (None,0):
        changed=changed or abs(secondary_value-prev["secondary_value"])/abs(prev["secondary_value"])*100>=pct
    if changed:
        db.execute("INSERT INTO alerts(user_id,metric,metric_id,alert_type,message,severity) VALUES(?,?,?,?,?,?)",(user_id,metric,metric_id,"change","Chỉ số thay đổi đột ngột so với lần đo trước; hãy đo lại đúng cách và theo dõi.","warning"))

def validate_measurement(x):
    if x.metric not in METRICS: raise HTTPException(400,"Loại chỉ số không hợp lệ.")
    if not math.isfinite(x.value) or (x.secondary_value is not None and not math.isfinite(x.secondary_value)):
        raise HTTPException(400,"Giá trị đo phải là số hữu hạn.")
    if not x.unit.strip(): raise HTTPException(400,"Đơn vị đo không được để trống.")
    try: datetime.fromisoformat(x.measured_at.replace("Z","+00:00"))
    except ValueError: raise HTTPException(400,"Thời điểm phải ở dạng ISO.")
    if x.metric=="blood_pressure" and x.secondary_value is None: raise HTTPException(400,"Huyết áp cần tâm thu và tâm trương.")
    if x.metric!="blood_pressure" and x.secondary_value is not None: raise HTTPException(400,"Chỉ số này không nhận giá trị phụ.")

@app.post("/api/metrics")
def add_metric(x:Measurement,u=Depends(only_user)):
    validate_measurement(x)
    with connect() as db:
        metric_id=store_measurement(db,u["id"],x.metric,x.value,x.secondary_value,x.unit,x.measured_at,x.note)
    return {"id":metric_id,"message":"Đã lưu."}

@app.put("/api/metrics/{mid}")
def update_metric(mid:int,x:Measurement,u=Depends(only_user)):
    validate_measurement(x)
    with connect() as db:
        c=db.execute("UPDATE metrics SET metric=?,value=?,secondary_value=?,unit=?,measured_at=?,note=? WHERE id=? AND user_id=?",(x.metric,x.value,x.secondary_value,x.unit,x.measured_at,x.note,mid,u["id"]))
        if not c.rowcount: raise HTTPException(404,"Không tìm thấy.")
        # Cảnh báo cũ dựa trên số liệu trước khi sửa nên phải tính lại.
        db.execute("DELETE FROM alerts WHERE metric_id=? AND user_id=?",(mid,u["id"]))
        evaluate_alerts(db,u["id"],mid,x.metric,x.value,x.secondary_value,x.measured_at)
    return {"message":"Đã cập nhật số đo."}

@app.delete("/api/metrics/{mid}")
def delete_metric(mid:int,u=Depends(only_user)):
    with connect() as db:
        # Alerts reference metric_id without a foreign-key constraint; remove
        # the owner's related alerts in the same transaction to avoid orphans.
        db.execute("DELETE FROM alerts WHERE metric_id=? AND user_id=?",(mid,u["id"]))
        c=db.execute("DELETE FROM metrics WHERE id=? AND user_id=?",(mid,u["id"]))
        if not c.rowcount: raise HTTPException(404,"Không tìm thấy.")
    return {"message":"Đã xóa."}

@app.post("/api/metrics/import-csv")
async def import_csv(file:UploadFile=File(...),u=Depends(only_user)):
    if not file.filename or not file.filename.lower().endswith(".csv"): raise HTTPException(400,"Chỉ nhận CSV.")
    raw=await file.read()
    if len(raw)>2_000_000: raise HTTPException(413,"File quá lớn.")
    try: rows=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    except Exception: raise HTTPException(400,"CSV không hợp lệ.")
    if not rows.fieldnames or not {"metric","value","measured_at"}.issubset(set(rows.fieldnames)):
        raise HTTPException(400,"CSV cần có các cột metric,value,measured_at.")
    count=0; skipped=0
    with connect() as db:
        for r in rows:
            try:
                metric=(r.get("metric") or "").strip()
                if metric not in METRICS: raise ValueError()
                measured_at=(r.get("measured_at") or "").strip()
                datetime.fromisoformat(measured_at.replace("Z","+00:00"))
                v=float(r["value"]); sv=float(r["secondary_value"]) if (r.get("secondary_value") or "").strip() else None
                if not math.isfinite(v) or v<=0 or (sv is not None and (not math.isfinite(sv) or sv<=0)): raise ValueError()
                unit=(r.get("unit") or "").strip()
                if not unit or len(unit)>20: raise ValueError()
                if metric=="blood_pressure" and sv is None: raise ValueError()
                if metric!="blood_pressure" and sv is not None: raise ValueError()
                store_measurement(db,u["id"],metric,v,sv,unit,measured_at,(r.get("note") or "CSV")[:500])
                count+=1
            except (ValueError,KeyError,TypeError):
                skipped+=1
    return {"inserted":count,"skipped":skipped}

@app.post("/api/thresholds")
def set_limit(x:Limit,u=Depends(only_user)):
    if x.metric not in METRICS: raise HTTPException(400,"Loại chỉ số không hợp lệ.")
    threshold_values=(x.min_value,x.max_value,x.min_secondary,x.max_secondary,x.sudden_change_pct)
    if any(v is not None and not math.isfinite(v) for v in threshold_values): raise HTTPException(400,"Các ngưỡng phải là số hữu hạn.")
    if all(v is None for v in (x.min_value,x.max_value,x.min_secondary,x.max_secondary)): raise HTTPException(400,"Cần nhập ít nhất một ngưỡng.")
    if x.min_value is not None and x.max_value is not None and x.min_value>=x.max_value: raise HTTPException(400,"Ngưỡng dưới phải nhỏ hơn ngưỡng trên.")
    if x.min_secondary is not None and x.max_secondary is not None and x.min_secondary>=x.max_secondary: raise HTTPException(400,"Ngưỡng phụ dưới phải nhỏ hơn ngưỡng phụ trên.")
    if x.metric!="blood_pressure" and (x.min_secondary is not None or x.max_secondary is not None): raise HTTPException(400,"Chỉ huyết áp mới có ngưỡng phụ.")
    if not x.source_url.startswith(("https://","http://")): raise HTTPException(400,"URL nguồn phải bắt đầu bằng http:// hoặc https://.")
    with connect() as db:
        db.execute("""INSERT INTO thresholds(user_id,metric,min_value,max_value,min_secondary,max_secondary,sudden_change_pct,source_name,source_url,context)
        VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(user_id,metric) DO UPDATE SET min_value=excluded.min_value,max_value=excluded.max_value,
        min_secondary=excluded.min_secondary,max_secondary=excluded.max_secondary,sudden_change_pct=excluded.sudden_change_pct,
        source_name=excluded.source_name,source_url=excluded.source_url,context=excluded.context""",
        (u["id"],x.metric,x.min_value,x.max_value,x.min_secondary,x.max_secondary,x.sudden_change_pct,x.source_name,x.source_url,x.context))
    return {"message":"Đã lưu ngưỡng và nguồn."}

@app.get("/api/thresholds")
def limits(u=Depends(only_user)):
    with connect() as db: return [dict(r) for r in db.execute("SELECT * FROM thresholds WHERE user_id=?",(u["id"],)).fetchall()]

@app.get("/api/alerts")
def alerts(u=Depends(only_user)):
    # Preserve the original list response for existing dashboard clients.
    with connect() as db:
        return [dict(r) for r in db.execute(
            "SELECT * FROM alerts WHERE user_id=? ORDER BY created_at DESC, id DESC",
            (u["id"],)
        ).fetchall()]


@app.get("/api/alerts/history")
def alert_history(
    limit: int = 50,
    offset: int = 0,
    unread_only: bool = False,
    u=Depends(only_user),
):
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(400, "Phân trang không hợp lệ.")
    with connect() as db:
        where = "user_id=?"
        params = [u["id"]]
        if unread_only:
            where += " AND acknowledged=0"
        total = db.execute(
            f"SELECT COUNT(*) FROM alerts WHERE {where}", params
        ).fetchone()[0]
        rows = db.execute(
            f"SELECT * FROM alerts WHERE {where} "
            "ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        ).fetchall()
        return {"items": [dict(row) for row in rows], "total": total,
                "limit": limit, "offset": offset}


@app.patch("/api/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int, u=Depends(only_user)):
    with connect() as db:
        cursor = db.execute(
            "UPDATE alerts SET acknowledged=1 WHERE id=? AND user_id=?",
            (alert_id, u["id"]),
        )
        if not cursor.rowcount:
            raise HTTPException(404, "Không tìm thấy cảnh báo.")
    return {"message": "Đã đánh dấu cảnh báo đã đọc."}

@app.get("/api/goals")
def get_goals(u=Depends(only_user)):
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT * FROM metric_goals WHERE user_id=?",(u["id"],)).fetchall()]

@app.post("/api/goals")
def set_goal(x:Goal,u=Depends(only_user)):
    if x.metric not in METRICS: raise HTTPException(400,"Loại chỉ số không hợp lệ.")
    with connect() as db:
        db.execute("INSERT INTO metric_goals(user_id,metric,target_value,unit) VALUES(?,?,?,?) ON CONFLICT(user_id,metric) DO UPDATE SET target_value=excluded.target_value,unit=excluded.unit",(u["id"],x.metric,x.target_value,x.unit))
    return {"message":"Đã lưu mục tiêu."}

@app.get("/api/analytics/trends")
def trends(metric:str,period:str="month",u=Depends(only_user)):
    if metric not in METRICS or period not in {"day","week","month","all"}: raise HTTPException(400,"Tham số không hợp lệ.")
    cutoff={"day":"-1 day","week":"-7 days","month":"-30 days"}.get(period)
    with connect() as db:
        sql="SELECT value,secondary_value,unit,measured_at FROM metrics WHERE user_id=? AND metric=?";args=[u["id"],metric]
        if cutoff: sql+=" AND measured_at>=datetime('now',?)";args.append(cutoff)
        rows=[dict(r) for r in db.execute(sql+" ORDER BY measured_at",args).fetchall()]
    result=analyze_series([r["value"] for r in rows])
    with connect() as db:
        goal=db.execute("SELECT target_value,unit FROM metric_goals WHERE user_id=? AND metric=?",(u["id"],metric)).fetchone()
    result["goal"] = dict(goal) if goal else None
    if metric=="blood_pressure": result["diastolic"]=analyze_series([r["secondary_value"] for r in rows if r["secondary_value"] is not None])
    return {"metric":metric,"records":rows,"analysis":result}

def validate_reminder(x):
    if x.reminder_type not in {"measure","medicine","exercise","other"}: raise HTTPException(400,"Loại nhắc không hợp lệ.")
    if x.repeat_rule not in {"none","daily","weekly"}: raise HTTPException(400,"Chu kỳ nhắc không hợp lệ.")
    try: datetime.fromisoformat(x.due_at.replace("Z","+00:00"))
    except ValueError: raise HTTPException(400,"Thời điểm nhắc phải ở dạng ISO.")

@app.post("/api/reminders")
def add_reminder(x:Reminder,u=Depends(only_user)):
    validate_reminder(x)
    with connect() as db: c=db.execute("INSERT INTO reminders(user_id,reminder_type,title,due_at,repeat_rule) VALUES(?,?,?,?,?)",(u["id"],x.reminder_type,x.title,x.due_at,x.repeat_rule))
    return {"id":c.lastrowid}

@app.get("/api/reminders")
def reminders(u=Depends(only_user)):
    with connect() as db: return [dict(r) for r in db.execute("SELECT * FROM reminders WHERE user_id=? AND active=1 ORDER BY due_at",(u["id"],)).fetchall()]

@app.put("/api/reminders/{rid}")
def update_reminder(rid:int,x:Reminder,u=Depends(only_user)):
    validate_reminder(x)
    with connect() as db:
        c=db.execute("UPDATE reminders SET reminder_type=?,title=?,due_at=?,repeat_rule=? WHERE id=? AND user_id=? AND active=1",(x.reminder_type,x.title,x.due_at,x.repeat_rule,rid,u["id"]))
    if not c.rowcount: raise HTTPException(404,"Không tìm thấy.")
    return {"message":"Đã cập nhật nhắc nhở."}

@app.delete("/api/reminders/{rid}")
def remove_reminder(rid:int,u=Depends(only_user)):
    with connect() as db: c=db.execute("UPDATE reminders SET active=0 WHERE id=? AND user_id=?",(rid,u["id"]))
    if not c.rowcount: raise HTTPException(404,"Không tìm thấy.")
    return {"message":"Đã tắt."}

@app.post("/api/shares")
def share(x:ShareRequest,u=Depends(only_user)):
    if not x.consent: raise HTTPException(400,"Bạn phải xác nhận đồng ý.")
    if x.scope not in {"metrics","profile_and_metrics"}: raise HTTPException(400,"Phạm vi chia sẻ không hợp lệ.")
    with connect() as db:
        v=db.execute("SELECT id,role FROM users WHERE username=? AND active=1",(x.viewer_username,)).fetchone()
        if not v or v["role"]!="viewer": raise HTTPException(404,"Không tìm thấy tài khoản viewer.")
        db.execute("INSERT INTO shares(owner_id,viewer_id,scope,revoked_at) VALUES(?,?,?,NULL) ON CONFLICT(owner_id,viewer_id,scope) DO UPDATE SET consented_at=CURRENT_TIMESTAMP,revoked_at=NULL,expires_at=NULL",(u["id"],v["id"],x.scope))
    return {"message":"Đã chia sẻ theo sự đồng ý."}

@app.get("/api/shares")
def shares(u=Depends(only_user)):
    with connect() as db: return [dict(r) for r in db.execute("SELECT s.*,v.username viewer_username FROM shares s JOIN users v ON v.id=s.viewer_id WHERE owner_id=?",(u["id"],)).fetchall()]

@app.put("/api/shares/{sid}")
def update_share(sid:int,x:ShareUpdate,u=Depends(only_user)):
    if x.scope not in {"metrics","profile_and_metrics"}: raise HTTPException(400,"Phạm vi chia sẻ không hợp lệ.")
    expires=None
    if x.expires_at:
        try: when=datetime.fromisoformat(x.expires_at.replace("Z","+00:00"))
        except ValueError: raise HTTPException(400,"Thời hạn phải ở dạng ISO.")
        if when.tzinfo is None: when=when.replace(tzinfo=timezone.utc)
        if when<=datetime.now(timezone.utc): raise HTTPException(400,"Thời hạn phải ở tương lai.")
        expires=when.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with connect() as db:
        row=db.execute("SELECT viewer_id FROM shares WHERE id=? AND owner_id=? AND revoked_at IS NULL",(sid,u["id"])).fetchone()
        if not row: raise HTTPException(404,"Không có quyền chia sẻ.")
        if db.execute("SELECT 1 FROM shares WHERE owner_id=? AND viewer_id=? AND scope=? AND id<>?",(u["id"],row["viewer_id"],x.scope,sid)).fetchone():
            raise HTTPException(409,"Đã có bản ghi chia sẻ phạm vi này; hãy thu hồi rồi chia sẻ lại.")
        db.execute("UPDATE shares SET scope=?,expires_at=? WHERE id=?",(x.scope,expires,sid))
    return {"message":"Đã cập nhật quyền chia sẻ."}

@app.delete("/api/shares/{sid}")
def revoke(sid:int,u=Depends(only_user)):
    with connect() as db: c=db.execute("UPDATE shares SET revoked_at=CURRENT_TIMESTAMP WHERE id=? AND owner_id=? AND revoked_at IS NULL",(sid,u["id"]))
    if not c.rowcount: raise HTTPException(404,"Không có quyền chia sẻ.")
    return {"message":"Đã thu hồi."}

@app.get("/api/shared/mine")
def my_shared_owners(u=Depends(current_user)):
    if u["role"]!="viewer": raise HTTPException(403,"Chỉ viewer.")
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT s.owner_id,s.scope,s.consented_at FROM shares s JOIN users owner ON owner.id=s.owner_id WHERE s.viewer_id=? AND s.revoked_at IS NULL AND (s.expires_at IS NULL OR s.expires_at>datetime('now')) AND owner.active=1 AND owner.role='user'",(u["id"],)).fetchall()]

@app.get("/api/shared/{owner_id}/metrics")
def shared_metrics(owner_id: int, u=Depends(current_user)):
    if u["role"] != "viewer":
        raise HTTPException(403, "Chỉ viewer.")

    with connect() as db:
        s = db.execute(
            """
            SELECT 1 FROM shares s
            JOIN users owner ON owner.id=s.owner_id AND owner.active=1 AND owner.role='user'
            WHERE owner_id=?
              AND viewer_id=?
              AND revoked_at IS NULL
              AND (s.expires_at IS NULL OR s.expires_at>datetime('now'))
              AND scope IN ('metrics', 'profile_and_metrics')
            LIMIT 1
            """,
            (owner_id, u["id"])
        ).fetchone()

        if not s:
            raise HTTPException(
                403,
                "Chưa được chủ tài khoản cho phép."
            )

        rows = db.execute(
            """
            SELECT metric, value, secondary_value, unit, measured_at
            FROM metrics
            WHERE user_id=?
            ORDER BY measured_at DESC
            """,
            (owner_id,)
        ).fetchall()

        return [dict(r) for r in rows]


@app.get("/api/shared/{owner_id}/profile")
def shared_profile(owner_id: int, u=Depends(current_user)):
    if u["role"] != "viewer":
        raise HTTPException(403, "Chỉ viewer.")

    with connect() as db:
        s = db.execute(
            """
            SELECT 1 FROM shares s
            JOIN users owner ON owner.id=s.owner_id AND owner.active=1 AND owner.role='user'
            WHERE owner_id=?
              AND viewer_id=?
              AND revoked_at IS NULL
              AND (s.expires_at IS NULL OR s.expires_at>datetime('now'))
              AND scope = 'profile_and_metrics'
            LIMIT 1
            """,
            (owner_id, u["id"])
        ).fetchone()

        if not s:
            raise HTTPException(
                403,
                "Chủ tài khoản chưa đồng ý chia sẻ hồ sơ."
            )

        p = db.execute(
            """
            SELECT full_name, birth_date, sex, height_cm,
                   medical_history, health_goals
            FROM profiles
            WHERE user_id=?
            """,
            (owner_id,)
        ).fetchone()

        return dict(p) if p else {}


def _excel_safe(value):
    """Keep user-controlled text from being interpreted as an Excel formula."""
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def report_rows(user_id,metric,from_date,to_date):
    if metric and metric not in METRICS: raise HTTPException(400,"Loại chỉ số không hợp lệ.")
    if from_date and to_date and from_date>to_date: raise HTTPException(400,"Khoảng ngày không hợp lệ.")
    sql="SELECT metric,value,secondary_value,unit,measured_at,note FROM metrics WHERE user_id=?";args=[user_id]
    if metric: sql+=" AND metric=?";args.append(metric)
    if from_date: sql+=" AND substr(measured_at,1,10)>=?";args.append(from_date.isoformat())
    if to_date: sql+=" AND substr(measured_at,1,10)<=?";args.append(to_date.isoformat())
    with connect() as db: return db.execute(sql+" ORDER BY measured_at",args).fetchall()

@app.get("/api/reports/export.xlsx")
def export_xlsx(metric:str|None=None,from_date:date|None=None,to_date:date|None=None,u=Depends(only_user)):
    rows=report_rows(u["id"],metric,from_date,to_date)
    w=Workbook();s=w.active;s.title="Health metrics";s.append(["Metric","Value","Secondary value","Unit","Measured at","Note"])
    for r in rows:s.append([_excel_safe(value) for value in r])
    ai=w.create_sheet("AI methods and sources")
    ai.append(["Item","Disclosure"])
    ai.append(["Trend analysis","Moving average (up to 3 samples), ordinary least squares linear regression, Z-score outlier flag (at least 5 samples)."])
    ai.append(["Limitations","Statistical trend summary only; not a diagnosis, prediction of disease, or treatment recommendation."])
    ai.append(["AI-assisted content","Code scaffolding and test suggestions were AI-assisted; see docs/AI_USAGE.md for disclosure and team evidence log."])
    ai.append(["Threshold source - WHO hypertension","https://www.who.int/news-room/fact-sheets/detail/hypertension"])
    ai.append(["Threshold source - WHO diabetes","https://www.who.int/news-room/fact-sheets/detail/diabetes"])
    ai.append(["Physical activity - WHO","https://www.who.int/news-room/fact-sheets/detail/physical-activity"])
    ai.append(["Sleep - CDC","https://www.cdc.gov/sleep/about/index.html"])
    b=io.BytesIO();w.save(b);b.seek(0)
    return StreamingResponse(b,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",headers={"Content-Disposition":"attachment; filename=health_report.xlsx"})

@app.get("/api/reports/export.pdf")
def export_pdf(metric:str|None=None,from_date:date|None=None,to_date:date|None=None,u=Depends(only_user)):
    from fastapi.responses import StreamingResponse
    buffer=io.BytesIO()
    rows=report_rows(u["id"],metric,from_date,to_date)
    pdf=canvas.Canvas(buffer,pagesize=A4)
    width,height=A4
    y=height-45
    # Embed DejaVu Sans so Vietnamese tone marks render in the Docker image.
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    if os.path.exists(font_path):
        if "HealthBotDejaVu" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("HealthBotDejaVu", font_path))
        body_font = heading_font = "HealthBotDejaVu"
    else:
        body_font, heading_font = "Helvetica", "Helvetica-Bold"
    pdf.setFont(heading_font,15)
    pdf.drawString(40,y,"PERSONAL HEALTH SUMMARY")
    y-=25
    pdf.setFont(body_font,9)
    pdf.drawString(40,y,"Personal records - informational only; not a medical diagnosis")
    y-=16
    pdf.drawString(40,y,"AI: moving average, OLS linear regression and Z-score; see docs/AI_USAGE.md")
    y-=16
    pdf.drawString(40,y,"Sources: WHO hypertension/diabetes; CDC sleep. Details in project README.")
    y-=25
    def draw_pdf_header():
        pdf.setFont(heading_font, 15)
        pdf.drawString(40, height-45, "PERSONAL HEALTH SUMMARY")
        pdf.setFont(body_font, 9)
        pdf.drawString(40, height-70, "Personal records - informational only; not a medical diagnosis")
        pdf.drawString(40, height-86, "AI: moving average, OLS linear regression and Z-score; see docs/AI_USAGE.md")
        pdf.drawString(40, height-102, "Sources: WHO hypertension/diabetes; CDC sleep. Details in project README.")

    for row in rows:
        line=str(row["measured_at"])[:16]+" | "+str(row["metric"])+": "+str(row["value"])+" "+str(row["unit"])
        if row["secondary_value"] is not None:
            line += " / "+str(row["secondary_value"])
        if y < 45:
            pdf.showPage()
            draw_pdf_header()
            y = height - 125
        pdf.drawString(40, y, line[:115])
        y -= 14
    pdf.save()
    buffer.seek(0)
    return StreamingResponse(buffer,media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=health_report.pdf"})

@app.get("/")
def home():
    from pathlib import Path
    from fastapi.responses import HTMLResponse
    page = Path(__file__).parent / "static" / "index.html"
    return HTMLResponse(page.read_text(encoding="utf-8"))


# Feature routers are imported after core auth dependencies are defined.
from .features.chatbot import router as chatbot_router

app.include_router(chatbot_router)

# Dedicated feature routers are registered exactly once.
# Chatbot routes live in features/chatbot.py; medication and appointment
# routes live in their own modules. The older integrated router duplicated
# these endpoints and could silently shadow the dedicated implementations.
from .medications import router as medications_router
from .appointments import router as appointments_router

app.include_router(medications_router)
app.include_router(appointments_router)

@app.exception_handler(RequestValidationError)
async def validation_error_handler(request, exc):
    # Không lặp lại dữ liệu đầu vào: NaN/Infinity không mã hóa được sang JSON.
    errors=[{"loc":list(e.get("loc",())),"msg":e.get("msg",""),"type":e.get("type","")} for e in exc.errors()]
    return JSONResponse(status_code=422,content={"detail":errors})

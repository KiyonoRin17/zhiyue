"""智约 · 校园共享空间预约平台 —— Flask 后端入口。

启动：python backend/app.py  →  http://127.0.0.1:5000
"""
import hashlib
import os
import sys
import threading
import time
from datetime import date, timedelta

from flask import Flask, jsonify, request, send_from_directory

# 保证从任意目录启动都能 import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import config
from backend.db import init_db, get_connection, transaction, INSERT_IGNORE, now_str
from backend.services import booking as bs
from backend.services import stats as st
from backend.services import recommend as rec
from backend.services.slot import validate_slot

app = Flask(__name__, static_folder=None)
app.secret_key = config.SECRET_KEY


def ok(data=None, **extra):
    resp = {"code": config.ERR_OK, "message": "ok"}
    if data is not None:
        resp["data"] = data
    resp.update(extra)
    return jsonify(resp)


def fail(code, message=None):
    return jsonify({"code": code, "message": message or config.ERROR_MESSAGES.get(code, "error")}), 400


def _hash_pw(pw):
    return hashlib.sha256(("zhiyue:" + pw).encode()).hexdigest()


def seed():
    """初始化演示数据（幂等）。"""
    init_db()
    with transaction() as conn:
        if conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] > 0:
            return
        venues = [
            ("A101", "静研研讨间", "研讨间", 8, "图书馆 1F", "白板,电源", 0),
            ("A102", "协作研讨间", "研讨间", 12, "图书馆 1F", "投影,白板,电源", 0),
            ("B201", "自习室一", "自习室", 40, "教学楼 B 座 2F", "电源,隔音", 0),
            ("B202", "自习室二", "自习室", 60, "教学楼 B 座 3F", "电源", 0),
            ("C301", "多功能活动室", "活动室", 80, "学生活动中心 3F", "投影,音响,电源", 1),
            ("D401", "创新实验室", "实验室", 24, "工程中心 4F", "电脑,电源", 1),
        ]
        for code, name, vtype, cap, loc, fac, approval in venues:
            conn.execute(
                "INSERT INTO venues (code,name,venue_type,capacity,location,facilities,need_approval) "
                "VALUES (?,?,?,?,?,?,?)", (code, name, vtype, cap, loc, fac, approval)
            )
        for wd in range(5):
            for vid in range(1, len(venues) + 1):
                conn.execute(
                    f"{INSERT_IGNORE} INTO venue_slots (venue_id,weekday,start_time,end_time) VALUES (?,?,?,?)",
                    (vid, wd, "08:00", "22:00"),
                )
        users = [
            ("20240001", "张三", config.ROLE_STUDENT, "软件工程", None),
            ("20240002", "李四", config.ROLE_STUDENT, "计算机科学", None),
            ("20240003", "王五", config.ROLE_STUDENT, "软件工程", None),
            ("T001", "赵管理员", config.ROLE_VENUE_ADMIN, "图书馆", 1),
            ("ADMIN", "学院管理员", config.ROLE_COLLEGE_ADMIN, "学院", None),
        ]
        for sid, name, role, college, vid in users:
            conn.execute(
                "INSERT INTO users (student_id,name,password_hash,role,college,managed_venue_id) VALUES (?,?,?,?,?,?)",
                (sid, name, _hash_pw("123456"), role, college, vid),
            )
        # 历史预约 10 条（作业三：演示时页面不为空），分布在过去 7 天，状态多样
        import secrets as _secrets
        statuses = ["completed", "completed", "completed", "completed", "completed",
                    "no_show", "cancelled", "completed", "completed", "no_show"]
        for i, st in enumerate(statuses):
            d = (date.today() - timedelta(days=(i % 7) + 1)).isoformat()
            start = ["09:00", "10:30", "14:00", "15:30"][i % 4]
            end = ["10:00", "11:30", "15:00", "16:30"][i % 4]
            conn.execute(
                "INSERT INTO bookings (booking_no,user_id,venue_id,booking_date,start_time,end_time,"
                "purpose,attendee_count,status,checkin_code,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (f"ZYHIST{i:04d}", 1, (i % 6) + 1, d, start, end,
                 "历史演示", 4, st, _secrets.token_urlsafe(12), now_str()),
            )


def auto_release_worker():
    """后台线程：每 30 秒执行一次未签到自动释放。"""
    while True:
        try:
            bs.auto_release()
        except Exception:
            pass
        time.sleep(30)


# ---------- 静态页面 ----------
@app.get("/")
def index():
    return send_from_directory(os.path.join(config.BASE_DIR, "frontend"), "index.html")


@app.get("/static/<path:filename>")
def static_files(filename):
    # 本地上传的文件走 data/uploads，其余走前端静态资源
    if filename.startswith("uploads/"):
        return send_from_directory(config.STORAGE_LOCAL_DIR, filename[len("uploads/"):])
    return send_from_directory(os.path.join(config.BASE_DIR, "frontend"), filename)


# ---------- 认证 ----------
@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    sid = data.get("student_id", "").strip()
    pw = data.get("password", "")
    conn = get_connection()
    try:
        u = conn.execute("SELECT * FROM users WHERE student_id=?", (sid,)).fetchone()
    finally:
        conn.close()
    if not u or u["password_hash"] != _hash_pw(pw):
        return fail(config.ERR_INVALID_CREDENTIALS)
    return ok({
        "id": u["id"], "student_id": u["student_id"], "name": u["name"], "role": u["role"],
        "credit_score": u["credit_score"], "no_show_count": u["no_show_count"],
        "banned_until": u["banned_until"], "managed_venue_id": u["managed_venue_id"],
    })


@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    sid = data.get("student_id", "").strip()
    name = data.get("name", "").strip()
    pw = data.get("password", "")
    if not sid or not name or not pw:
        return fail(config.ERR_INVALID_CREDENTIALS, "参数不完整")
    with transaction() as conn:
        if conn.execute("SELECT 1 FROM users WHERE student_id=?", (sid,)).fetchone():
            return fail(config.ERR_USER_EXISTS)
        cur = conn.execute(
            "INSERT INTO users (student_id,name,password_hash,role,college) VALUES (?,?,?,?,?)",
            (sid, name, _hash_pw(pw), config.ROLE_STUDENT, data.get("college", "")),
        )
        row = conn.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    return ok({"id": row["id"], "student_id": sid, "name": name, "role": row["role"]})


# ---------- 场地 ----------
@app.get("/api/venues")
def venues():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM venues WHERE status='active' ORDER BY id").fetchall()
        return ok([dict(r) for r in rows])
    finally:
        conn.close()


@app.get("/api/availability")
def availability():
    venue_id = request.args.get("venue_id", type=int)
    d = request.args.get("date") or date.today().isoformat()
    result, code = bs.query_availability(venue_id, d)
    if code:
        return fail(code)
    return ok(result)


# ---------- 预约 ----------
@app.post("/api/bookings")
def create_booking():
    data = request.get_json(silent=True) or {}
    b, code = bs.create_booking(
        int(data.get("user_id", 0)), int(data.get("venue_id", 0)),
        data.get("date", ""), data.get("start", ""), data.get("end", ""),
        data.get("purpose", ""), int(data.get("attendee_count", 1)),
    )
    if code:
        return fail(code)
    return ok(b)


@app.get("/api/bookings")
def my_bookings():
    uid = request.args.get("user_id", type=int)
    rows, code = bs.get_my_bookings(uid)
    return ok(rows)


@app.post("/api/checkin")
def checkin():
    data = request.get_json(silent=True) or {}
    b, code = bs.checkin(int(data.get("booking_id", 0)), int(data.get("user_id", 0)),
                         data.get("code"), data.get("photo_url", ""))
    if code:
        return fail(code)
    return ok(b)


@app.post("/api/bookings/<int:bid>/cancel")
def cancel(bid):
    data = request.get_json(silent=True) or {}
    b, code = bs.cancel_booking(bid, int(data.get("user_id", 0)))
    if code:
        return fail(code)
    return ok(b)


@app.post("/api/bookings/<int:bid>/approve")
def approve(bid):
    data = request.get_json(silent=True) or {}
    b, code = bs.approve_booking(bid, int(data.get("admin_id", 0)), data.get("approve", True))
    if code:
        return fail(code)
    return ok(b)


@app.post("/api/auto-release")
def auto_release_now():
    return ok({"released": bs.auto_release()})


# ---------- 统计 ----------
@app.get("/api/stats/utilization")
def utilization():
    venue_id = request.args.get("venue_id", type=int)
    days = request.args.get("days", type=int) or 7
    return ok(st.utilization(venue_id, days))


@app.get("/api/stats/no-show")
def no_show():
    return ok(st.no_show_list())


@app.get("/api/stats/pending")
def pending():
    venue_id = request.args.get("venue_id", type=int)
    return ok(st.pending_bookings(venue_id))


# ---------- AI 推荐 ----------
@app.post("/api/recommend")
def recommend():
    data = request.get_json(silent=True) or {}
    result, code = rec.recommend(
        int(data.get("user_id", 0)), data.get("requirement", ""),
        int(data.get("attendee_count", 1)), data.get("date"),
        data.get("start"), data.get("end"),
    )
    if code:
        return fail(code)
    return ok(result)


# ---------- 对象存储上传（作业三：签到照片 / 场地图片，二进制不进数据库） ----------
@app.post("/api/upload")
def upload():
    from backend import storage
    f = request.files.get("file")
    if f is None or not f.filename:
        return fail(config.ERR_UPLOAD_FAILED, "缺少文件字段 file")
    data = f.read()
    if not data:
        return fail(config.ERR_UPLOAD_FAILED, "文件为空")
    if len(data) > 8 * 1024 * 1024:
        return fail(config.ERR_UPLOAD_FAILED, "文件超过 8MB")
    result = storage.save(data, f.filename)
    return ok(result.as_dict())


@app.get("/api/storage/info")
def storage_info():
    from backend import storage
    return ok({"configured": config.STORAGE_TYPE, "active": storage.active_backend()})


# ---------- 规则卡参数（供前端展示与答辩解释） ----------
@app.get("/api/rules")
def rules():
    return ok({
        "slot_minutes": config.SLOT_MINUTES,
        "max_duration_minutes": config.MAX_DURATION_MINUTES,
        "buffer_minutes": config.BUFFER_MINUTES,
        "booking_window_days": config.BOOKING_WINDOW_DAYS,
        "auto_release_minutes": config.AUTO_RELEASE_MINUTES,
        "no_show_limit": config.NO_SHOW_LIMIT,
        "no_show_ban_days": config.NO_SHOW_BAN_DAYS,
    })


@app.get("/api/health")
def health():
    return ok({"status": "healthy", "version": "1.1", "past_slot_rule": True})


if __name__ == "__main__":
    seed()
    t = threading.Thread(target=auto_release_worker, daemon=True)
    t.start()
    print("智约后端已启动: http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=config.DEBUG, use_reloader=False)

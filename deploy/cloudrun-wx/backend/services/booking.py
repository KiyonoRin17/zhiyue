"""预约业务服务：下单、查询、签到、取消、自动释放、爽约处理。"""
import secrets
from datetime import datetime, date, timedelta
from .. import config
from ..db import transaction, now_str
from .slot import validate_slot, has_conflict


def _row_to_dict(row):
    return dict(row) if row else None


def create_booking(user_id, venue_id, booking_date, start, end, purpose="", attendee_count=1, today=None):
    """预约下单。返回 (booking_dict, err_code)。"""
    today = today or config.today_cn()
    ok, code = validate_slot(booking_date, start, end, today)
    if not ok:
        return None, code

    with transaction() as conn:
        # 用户状态检查
        user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not user:
            return None, config.ERR_INVALID_CREDENTIALS
        if user["banned_until"] and user["banned_until"] > config.today_cn().isoformat():
            return None, config.ERR_BANNED

        venue = conn.execute("SELECT * FROM venues WHERE id=? AND status='active'", (venue_id,)).fetchone()
        if not venue:
            return None, config.ERR_VENUE_NOT_FOUND
        if attendee_count > venue["capacity"]:
            return None, config.ERR_VENUE_CLOSED

        # 冲突判定：查同场地同日的状态有效的预约
        existing = conn.execute(
            "SELECT start_time, end_time FROM bookings "
            "WHERE venue_id=? AND booking_date=? AND status IN ('confirmed','checked_in','pending')",
            (venue_id, booking_date),
        ).fetchall()
        if has_conflict([(r["start_time"], r["end_time"]) for r in existing], start, end):
            return None, config.ERR_SLOT_CONFLICT

        booking_no = "ZY" + config.now_cn().strftime("%Y%m%d%H%M%S") + secrets.token_hex(2).upper()
        checkin_code = secrets.token_urlsafe(12)
        status = "pending" if venue["need_approval"] else "confirmed"
        cur = conn.execute(
            "INSERT INTO bookings (booking_no,user_id,venue_id,booking_date,start_time,end_time,"
            "purpose,attendee_count,status,checkin_code) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (booking_no, user_id, venue_id, booking_date, start, end, purpose, attendee_count, status, checkin_code),
        )
        row = conn.execute("SELECT * FROM bookings WHERE id=?", (cur.lastrowid,)).fetchone()
        return _row_to_dict(row), config.ERR_OK


def query_availability(venue_id, booking_date):
    """查询某场地某天的空档，返回 30 分钟时段及可预约状态。"""
    from .slot import generate_slots
    with transaction() as conn:
        venue = conn.execute("SELECT * FROM venues WHERE id=?", (venue_id,)).fetchone()
        if not venue:
            return None, config.ERR_VENUE_NOT_FOUND
        booked = conn.execute(
            "SELECT start_time, end_time FROM bookings "
            "WHERE venue_id=? AND booking_date=? AND status IN ('confirmed','checked_in','pending')",
            (venue_id, booking_date),
        ).fetchall()
        intervals = [(r["start_time"], r["end_time"]) for r in booked]
        result = []
        for s, e in generate_slots(booking_date, f"{venue['open_hour']:02d}:00", f"{venue['close_hour']:02d}:00"):
            conflict = has_conflict(intervals, s, e)
            # 当天已过去的时段标记为不可约（统一用北京时间）
            past = False
            if booking_date == config.today_cn().isoformat():
                end_dt = datetime.strptime(f"{booking_date} {e}", "%Y-%m-%d %H:%M")
                past = end_dt <= config.now_cn()
            result.append({"start": s, "end": e, "available": not conflict and not past})
        return {"venue_id": venue_id, "date": booking_date, "slots": result}, config.ERR_OK


def get_my_bookings(user_id):
    with transaction() as conn:
        rows = conn.execute(
            "SELECT b.*, v.name AS venue_name, v.location FROM bookings b "
            "JOIN venues v ON b.venue_id=v.id WHERE b.user_id=? ORDER BY b.booking_date DESC, b.start_time DESC",
            (user_id,),
        ).fetchall()
        return [_row_to_dict(r) for r in rows], config.ERR_OK


def checkin(booking_id, user_id, code=None, photo_url=""):
    """扫码签到。预约开始前 15 分钟至开始后 15 分钟内可签。
    photo_url 为上传到对象存储后的可访问 URL（作业三：签到照片存云端）。"""
    with transaction() as conn:
        b = conn.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        if not b:
            return None, config.ERR_BOOKING_NOT_FOUND
        if b["user_id"] != user_id:
            return None, config.ERR_NOT_OWNER
        if code and code != b["checkin_code"]:
            return None, config.ERR_INVALID_CREDENTIALS
        if b["status"] in ("checked_in", "completed"):
            return None, config.ERR_ALREADY_CHECKED_IN
        if b["status"] != "confirmed":
            return None, config.ERR_BOOKING_NOT_CANCELLABLE

        start_dt = datetime.strptime(f"{b['booking_date']} {b['start_time']}", "%Y-%m-%d %H:%M")
        now = config.now_cn()
        if now < start_dt - timedelta(minutes=config.AUTO_RELEASE_MINUTES):
            return None, config.ERR_CHECKIN_TOO_EARLY
        if now > start_dt + timedelta(minutes=config.AUTO_RELEASE_MINUTES):
            # 超时：标记爽约
            conn.execute("UPDATE bookings SET status='no_show' WHERE id=?", (booking_id,))
            _apply_no_show(conn, b["user_id"], booking_id)
            return None, config.ERR_CHECKIN_TOO_LATE

        conn.execute("UPDATE bookings SET status='checked_in' WHERE id=?", (booking_id,))
        conn.execute("INSERT INTO checkins (booking_id,user_id,method,photo_url) VALUES (?,?,?,?)",
                     (booking_id, user_id, "qr" if code else "manual", photo_url or ""))
        row = conn.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        return _row_to_dict(row), config.ERR_OK


def _apply_no_show(conn, user_id, booking_id):
    conn.execute("UPDATE users SET no_show_count=no_show_count+1, credit_score=credit_score-10 WHERE id=?", (user_id,))
    u = conn.execute("SELECT no_show_count FROM users WHERE id=?", (user_id,)).fetchone()
    conn.execute("INSERT INTO credit_events (user_id,booking_id,event_type,delta,note) VALUES (?,?,?,?,?)",
                 (user_id, booking_id, "no_show", -10, f"爽约累计 {u['no_show_count']} 次"))
    if u["no_show_count"] >= config.NO_SHOW_LIMIT:
        until = (config.today_cn() + timedelta(days=config.NO_SHOW_BAN_DAYS)).isoformat()
        conn.execute("UPDATE users SET banned_until=?, no_show_count=0 WHERE id=?", (until, user_id))


def auto_release():
    """定时任务：预约开始 15 分钟后未签到 → 自动释放并记爽约。"""
    released = 0
    with transaction() as conn:
        rows = conn.execute(
            "SELECT * FROM bookings WHERE status='confirmed'"
        ).fetchall()
        now = config.now_cn()
        for b in rows:
            start_dt = datetime.strptime(f"{b['booking_date']} {b['start_time']}", "%Y-%m-%d %H:%M")
            if now > start_dt + timedelta(minutes=config.AUTO_RELEASE_MINUTES):
                conn.execute("UPDATE bookings SET status='released' WHERE id=?", (b["id"],))
                _apply_no_show(conn, b["user_id"], b["id"])
                released += 1
    return released


def cancel_booking(booking_id, user_id):
    with transaction() as conn:
        b = conn.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        if not b:
            return None, config.ERR_BOOKING_NOT_FOUND
        if b["user_id"] != user_id:
            return None, config.ERR_NOT_OWNER
        if b["status"] not in ("confirmed", "pending"):
            return None, config.ERR_BOOKING_NOT_CANCELLABLE
        conn.execute("UPDATE bookings SET status='cancelled' WHERE id=?", (booking_id,))
        conn.execute("INSERT INTO credit_events (user_id,booking_id,event_type,delta,note) VALUES (?,?,?,?,?)",
                     (user_id, booking_id, "cancel", 0, "用户主动取消"))
        row = conn.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        return _row_to_dict(row), config.ERR_OK


def approve_booking(booking_id, admin_id, approve=True):
    """管理员审批待审预约。"""
    with transaction() as conn:
        b = conn.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        if not b:
            return None, config.ERR_BOOKING_NOT_FOUND
        adm = conn.execute("SELECT * FROM users WHERE id=?", (admin_id,)).fetchone()
        if not adm or adm["role"] not in (config.ROLE_VENUE_ADMIN, config.ROLE_COLLEGE_ADMIN):
            return None, config.ERR_PERMISSION_DENIED
        if adm["role"] == config.ROLE_VENUE_ADMIN and adm["managed_venue_id"] != b["venue_id"]:
            return None, config.ERR_PERMISSION_DENIED
        status = "confirmed" if approve else "cancelled"
        conn.execute("UPDATE bookings SET status=?, decided_at=?, decided_by=? WHERE id=?",
                     (status, now_str(), admin_id, booking_id))
        row = conn.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        return _row_to_dict(row), config.ERR_OK

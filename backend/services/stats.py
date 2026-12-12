"""利用率统计与爽约名单。"""
from datetime import date, timedelta
from .. import config
from ..db import get_connection


def utilization(venue_id=None, days=7):
    """近 N 天利用率：已占用时段数 / 总可预约时段数。"""
    conn = get_connection()
    try:
        sql = "SELECT * FROM venues WHERE status='active'"
        args = []
        if venue_id:
            sql += " AND id=?"
            args.append(venue_id)
        venues = conn.execute(sql, args).fetchall()
        result = []
        slots_per_day = (config.CLOSE_HOUR - config.OPEN_HOUR) * 60 // config.SLOT_MINUTES
        cutoff = (date.today() - timedelta(days=days)).isoformat()  # 跨库通用，避免 SQLite 专有 date()
        for v in venues:
            used = conn.execute(
                "SELECT COUNT(*) AS c FROM bookings WHERE venue_id=? AND status IN ('confirmed','checked_in','completed')"
                " AND booking_date >= ?",
                (v["id"], cutoff),
            ).fetchone()["c"]
            total = slots_per_day * days
            result.append({
                "venue_id": v["id"], "venue_name": v["name"],
                "used_slots": used, "total_slots": total,
                "utilization": round(used / total * 100, 2) if total else 0,
            })
        return result
    finally:
        conn.close()


def no_show_list():
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT u.id, u.student_id, u.name, u.no_show_count, u.credit_score, u.banned_until "
            "FROM users u WHERE u.no_show_count > 0 OR u.banned_until IS NOT NULL ORDER BY u.no_show_count DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def pending_bookings(venue_id=None):
    conn = get_connection()
    try:
        sql = ("SELECT b.*, v.name AS venue_name, u.name AS user_name FROM bookings b "
               "JOIN venues v ON b.venue_id=v.id JOIN users u ON b.user_id=u.id WHERE b.status='pending'")
        args = []
        if venue_id:
            sql += " AND b.venue_id=?"
            args.append(venue_id)
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()

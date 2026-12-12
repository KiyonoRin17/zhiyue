"""作业三初始化数据脚本：演示时页面不为空，且严格满足数量上限。

作业三要求：少于 3 个场地、5 个时段规则、10 条历史预约。
本脚本会**清空业务表后重建**，只灌入少量精选数据，适合部署后演示。
本地开发/跑测试请勿执行本脚本（测试依赖 app.seed 的 6 个场地）。

用法：
    python scripts/seed_demo.py                 # SQLite
    ZHIYUE_DB_TYPE=mysql python scripts/seed_demo.py   # MySQL（先配好环境变量）

数量（严格小于上限）：
    场地 2 个 / 时段规则 4 条 / 历史预约 8 条
"""
import hashlib
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import config
from backend.db import init_db, transaction, INSERT_IGNORE, now_str


def _hash_pw(pw):
    return hashlib.sha256(("zhiyue:" + pw).encode()).hexdigest()


def main():
    init_db()
    # 清空业务表（严格按依赖的反向顺序：先子表后父表，规避外键约束）
    # users 必须在 venues 之前删（users.managed_venue_id 引用 venues.id）
    with transaction() as conn:
        for t in ("checkins", "credit_events", "ai_recommend_logs", "bookings",
                  "venue_slots", "users", "venues"):
            conn.execute(f"DELETE FROM {t}")

    with transaction() as conn:
        # 1) 场地：2 个（< 3）
        venues = [
            ("A101", "静研研讨间", "研讨间", 8, "图书馆 1F", "白板,电源", 0),
            ("C301", "多功能活动室", "活动室", 80, "学生活动中心 3F", "投影,音响,电源", 1),
        ]
        venue_ids = []
        for code, name, vtype, cap, loc, fac, approval in venues:
            cur = conn.execute(
                "INSERT INTO venues (code,name,venue_type,capacity,location,facilities,need_approval) "
                "VALUES (?,?,?,?,?,?,?)", (code, name, vtype, cap, loc, fac, approval)
            )
            venue_ids.append(cur.lastrowid)

        # 2) 时段规则：4 条（< 5）——按星期几的开放模板
        rules = [(0, "08:00", "22:00"), (1, "08:00", "22:00"),
                 (2, "08:00", "22:00"), (3, "14:00", "22:00")]
        for wd, s, e in rules:
            conn.execute(
                f"{INSERT_IGNORE} INTO venue_slots (venue_id,weekday,start_time,end_time) VALUES (?,?,?,?)",
                (venue_ids[0], wd, s, e),
            )

        # 3) 用户：3 角色各一个（密码 123456，评审期间不修改）
        users = [
            ("20240001", "张三", config.ROLE_STUDENT, "软件工程", None),
            ("T001", "赵管理员", config.ROLE_VENUE_ADMIN, "图书馆", venue_ids[0]),
            ("ADMIN", "学院管理员", config.ROLE_COLLEGE_ADMIN, "学院", None),
        ]
        user_ids = []
        for sid, name, role, college, vid in users:
            cur = conn.execute(
                "INSERT INTO users (student_id,name,password_hash,role,college,managed_venue_id) "
                "VALUES (?,?,?,?,?,?)", (sid, name, _hash_pw("123456"), role, college, vid)
            )
            user_ids.append(cur.lastrowid)

        # 4) 历史预约：8 条（< 10），分布在过去 7 天，状态含 completed/no_show/cancelled
        import secrets
        statuses = ["completed", "completed", "completed", "completed",
                    "completed", "no_show", "cancelled", "completed"]
        for i, st in enumerate(statuses):
            d = (date.today() - timedelta(days=(i % 7) + 1)).isoformat()
            start = ["09:00", "10:30", "14:00", "15:30"][i % 4]
            end = ["10:00", "11:30", "15:00", "16:30"][i % 4]
            conn.execute(
                "INSERT INTO bookings (booking_no,user_id,venue_id,booking_date,start_time,end_time,"
                "purpose,attendee_count,status,checkin_code,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (f"ZYHIST{i:04d}", user_ids[0], venue_ids[i % 2], d, start, end,
                 "历史演示", 4, st, secrets.token_urlsafe(12), now_str()),
            )

    # 复核数量
    with transaction() as conn:
        n_venue = conn.execute("SELECT COUNT(*) c FROM venues").fetchone()["c"]
        n_rule = conn.execute("SELECT COUNT(*) c FROM venue_slots").fetchone()["c"]
        n_hist = conn.execute("SELECT COUNT(*) c FROM bookings").fetchone()["c"]

    print("初始化数据写入完成：")
    print(f"  场地 {n_venue} 个（要求 < 3）  {'OK' if n_venue < 3 else 'FAIL'}")
    print(f"  时段规则 {n_rule} 条（要求 < 5）  {'OK' if n_rule < 5 else 'FAIL'}")
    print(f"  历史预约 {n_hist} 条（要求 < 10） {'OK' if n_hist < 10 else 'FAIL'}")
    print("  演示账号：20240001 / T001 / ADMIN，密码 123456")
    assert n_venue < 3 and n_rule < 5 and n_hist < 10, "初始化数据超出作业三上限"


if __name__ == "__main__":
    main()

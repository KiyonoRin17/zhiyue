"""智约 · 端到端验收测试

运行：python scripts/test_api.py
使用 Flask test_client，不依赖运行中的服务器。
"""
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app import app, seed
from backend import config

c = app.test_client()
passed = 0
failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"[PASS] {name}")
    else:
        failed += 1
        print(f"[FAIL] {name}  {detail}")


def post(path, body):
    r = c.post(path, json=body)
    return r.status_code, r.get_json()


def get(path):
    r = c.get(path)
    return r.status_code, r.get_json()


def main():
    seed()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    print("\n=== 基础接口 ===")
    _, j = get("/api/health")
    check("健康检查", j["code"] == 0)
    _, j = get("/api/rules")
    rules = j["data"]
    check("规则卡六项参数", rules["slot_minutes"] == 30 and rules["buffer_minutes"] == 15
          and rules["no_show_limit"] == 3)
    _, j = get("/api/venues")
    check("场地列表 6 个", len(j["data"]) == 6, f"实际 {len(j['data'])}")

    print("\n=== 认证 ===")
    _, j = post("/api/login", {"student_id": "20240001", "password": "123456"})
    check("学生登录", j["code"] == 0)
    uid = j["data"]["id"]
    _, j = post("/api/login", {"student_id": "20240001", "password": "wrong"})
    check("错误密码拒绝", j["code"] == config.ERR_INVALID_CREDENTIALS)

    print("\n=== 六项规则卡边界用例 ===")
    cases = [
        ("结束早于开始", "11:00", "10:00", config.ERR_END_BEFORE_START),
        ("粒度不整除", "09:10", "10:10", config.ERR_GRANULARITY_MISMATCH),
        ("超过最长时长", "09:00", "13:00", config.ERR_DURATION_EXCEEDED),
        ("跨天/超开放时间", "23:00", "23:30", config.ERR_CROSS_DAY_FORBIDDEN),
        ("超出预约窗口", "09:00", "10:00", config.ERR_OUT_OF_WINDOW),
    ]
    for i, (name, s, e, expect) in enumerate(cases):
        d = (date.today() + timedelta(days=20)).isoformat() if i == 4 else tomorrow
        _, j = post("/api/bookings", {"user_id": uid, "venue_id": 2, "date": d, "start": s, "end": e})
        check("边界-" + name, j["code"] == expect, f"got {j['code']}, want {expect}")

    # 当天已过去的时段不可预约：预约今天 08:00-08:30（清晨，测试运行时必然已过）
    _, j = post("/api/bookings", {"user_id": uid, "venue_id": 2, "date": date.today().isoformat(),
                                  "start": "08:00", "end": "08:30"})
    check("边界-当天已过去时段被拒", j["code"] == config.ERR_PAST_SLOT, f"got {j['code']}, want {config.ERR_PAST_SLOT}")

    print("\n=== 预约与冲突 ===")
    _, j = post("/api/bookings", {"user_id": uid, "venue_id": 2, "date": tomorrow,
                                  "start": "10:00", "end": "11:00", "purpose": "研讨"})
    check("正常预约", j["code"] == 0, str(j))
    bid = j["data"]["id"] if j["code"] == 0 else None
    _, j = post("/api/bookings", {"user_id": uid, "venue_id": 2, "date": tomorrow,
                                  "start": "11:00", "end": "12:00"})
    check("首尾相接冲突(10-11 vs 11-12)", j["code"] == config.ERR_SLOT_CONFLICT, f"got {j['code']}")
    # 规则卡同时要求 30 分钟粒度与 15 分钟间隔：10:00-11:00 之后，
    # 11:15 虽满足间隔但不落在 30 分钟边界（应报 1002），最早可约时段为 11:30。
    _, j = post("/api/bookings", {"user_id": uid, "venue_id": 2, "date": tomorrow,
                                  "start": "11:15", "end": "12:00"})
    check("11:15 不满足粒度被拒", j["code"] == config.ERR_GRANULARITY_MISMATCH, f"got {j['code']}")
    _, j = post("/api/bookings", {"user_id": uid, "venue_id": 2, "date": tomorrow,
                                  "start": "11:30", "end": "12:00"})
    check("留间隔且合粒度可预约(11:30)", j["code"] == 0, f"got {j['code']}")

    print("\n=== 空档查询 ===")
    _, j = get(f"/api/availability?venue_id=2&date={tomorrow}")
    slots = j["data"]["slots"]
    check("空档按30分钟生成", len(slots) == 28, f"实际 {len(slots)}")
    busy = [s for s in slots if not s["available"]]
    check("冲突时段被标记不可约", len(busy) > 0)

    print("\n=== 我的预约 / 取消 ===")
    _, j = get(f"/api/bookings?user_id={uid}")
    check("我的预约列表", len(j["data"]) >= 2)
    if bid:
        _, j = post(f"/api/bookings/{bid}/cancel", {"user_id": uid})
        check("取消预约", j["code"] == 0 and j["data"]["status"] == "cancelled")

    print("\n=== AI 推荐 ===")
    _, j = post("/api/recommend", {"user_id": uid, "requirement": "8人研讨，需要白板",
                                   "attendee_count": 8, "date": tomorrow, "start": "14:00", "end": "15:00"})
    check("AI 推荐返回列表", j["code"] == 0 and len(j["data"]) > 0)
    if j["code"] == 0:
        check("推荐含理由", len(j["data"][0]["reasons"]) > 0)

    print("\n=== 统计 ===")
    _, j = get("/api/stats/utilization?days=7")
    check("利用率统计", j["code"] == 0 and len(j["data"]) == 6)
    _, j = get("/api/stats/no-show")
    check("爽约名单", j["code"] == 0)
    _, j = get("/api/stats/pending")
    check("待审批列表", j["code"] == 0)

    print("\n=== 自动释放 ===")
    _, j = post("/api/auto-release", {})
    check("自动释放接口", j["code"] == 0)

    print(f"\n{'='*40}")
    print(f"通过 {passed} 项，失败 {failed} 项")
    print("=" * 40)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

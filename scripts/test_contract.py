"""前后端契约联调测试（作业三）。

模拟前端 app.js 中 API.get / API.post 的调用与字段消费方式，
验证每个接口的响应契约：外层 {code, message, data}，code=0 时 data 结构可用，
code!=0 时 message 非空。目标：消除"本地能跑、联调就崩"的字段不一致问题。

运行：python scripts/test_contract.py
"""
import io
import json
import sys
from datetime import date, timedelta

sys.path.insert(0, ".")

from backend.app import app, seed


PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[PASS] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name}  {detail}")


def envelope(resp):
    """模拟前端 r.json() 后对 code/message 的强校验。"""
    j = resp.get_json()
    if not isinstance(j, dict) or "code" not in j or "message" not in j:
        return None
    return j


def get_data(resp):
    j = envelope(resp)
    if j is None or j.get("code") != 0 or "data" not in j:
        return None
    return j["data"]


def fields(obj, *names):
    """模拟前端渲染时读取字段：缺任一字段即视为契约破坏。"""
    if not isinstance(obj, dict):
        return False
    return all(n in obj for n in names)


def main():
    seed()
    c = app.test_client()
    print("=== 契约：外层响应结构 ===")
    r = c.get("/api/venues")
    j = envelope(r)
    check("响应含 code/message/data 三层", j is not None and set(["code", "message", "data"]) <= set(j), str(j)[:120] if j else "")
    check("成功 code=0", j is not None and j["code"] == 0)

    print("\n=== 契约：登录（前端读 user.id / role / name）===")
    data = get_data(c.post("/api/login", json={"student_id": "20240001", "password": "123456"}))
    check("登录 data 为对象", isinstance(data, dict))
    check("登录字段齐全", data and fields(data, "id", "student_id", "name", "role", "credit_score", "no_show_count", "banned_until", "managed_venue_id"), str(data))
    uid = data["id"] if data else 0
    bad = envelope(c.post("/api/login", json={"student_id": "20240001", "password": "wrong"}))
    check("失败响应 message 非空", bad and bad["code"] != 0 and bool(bad["message"]))

    print("\n=== 契约：场地列表（前端读 id/code/name/capacity/location/facilities）===")
    venues = get_data(c.get("/api/venues"))
    check("场地列表为数组", isinstance(venues, list) and len(venues) > 0)
    check("场地字段齐全", venues and fields(venues[0], "id", "code", "name", "venue_type", "capacity", "location", "facilities", "need_approval"), str(venues[0]) if venues else "")

    print("\n=== 契约：空档查询（前端读 start/end/available）===")
    vid = venues[0]["id"] if venues else 1
    d = (date.today() + timedelta(days=1)).isoformat()
    avail = get_data(c.get(f"/api/availability?venue_id={vid}&date={d}"))
    check("空档 data 结构", avail and fields(avail, "venue_id", "date", "slots"))
    check("时段字段齐全", avail and isinstance(avail["slots"], list) and fields(avail["slots"][0], "start", "end", "available"))

    print("\n=== 契约：预约下单（前端读 booking_no / status / checkin_code）===")
    # 选第一个可用时段
    slot = next((s for s in avail["slots"] if s["available"]), None) if avail else None
    if slot:
        bk = get_data(c.post("/api/bookings", json={
            "user_id": uid, "venue_id": vid, "date": d,
            "start": slot["start"], "end": slot["end"],
            "purpose": "契约测试", "attendee_count": 2,
        }))
        check("预约 data 字段齐全", bk and fields(bk, "id", "booking_no", "status", "checkin_code", "booking_date", "start_time", "end_time"), str(bk))
        bid = bk["id"] if bk else 0
    else:
        check("找到可用时段", False, "无可用时段，跳过预约契约")
        bid = 0

    print("\n=== 契约：我的预约（前端读 venue_name / location）===")
    books = get_data(c.get(f"/api/bookings?user_id={uid}"))
    check("我的预约为数组", isinstance(books, list))
    check("预约列表 join 字段", books and fields(books[0], "venue_name", "location", "status"), str(books[0]) if books else "")

    print("\n=== 契约：统计（前端读 utilization / used_slots / total_slots）===")
    util = get_data(c.get("/api/stats/utilization?days=7"))
    check("利用率数组", isinstance(util, list) and len(util) > 0)
    check("利用率字段齐全", util and fields(util[0], "venue_id", "venue_name", "used_slots", "total_slots", "utilization"))
    check("爽约名单数组", isinstance(get_data(c.get("/api/stats/no-show")), list))
    check("待审批数组", isinstance(get_data(c.get("/api/stats/pending")), list))

    print("\n=== 契约：AI 推荐（前端读 venue_name / score / reasons）===")
    rec = get_data(c.post("/api/recommend", json={
        "user_id": uid, "requirement": "8人研讨，需要白板",
        "attendee_count": 8, "date": d, "start": "14:00", "end": "15:00",
    }))
    check("推荐为数组", isinstance(rec, list) and len(rec) > 0)
    check("推荐字段齐全", rec and fields(rec[0], "venue_id", "venue_name", "score", "reasons"), str(rec[0]) if rec else "")

    print("\n=== 契约：对象存储（前端读 url / backend / key）===")
    up = get_data(c.post("/api/upload", data={"file": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"x" * 64), "s.png")}, content_type="multipart/form-data"))
    check("上传字段齐全", up and fields(up, "url", "backend", "key"), str(up))
    check("存储信息字段", fields(get_data(c.get("/api/storage/info")), "configured", "active"))

    print("\n=== 契约：规则卡参数（前端展示 / 答辩解释）===")
    rules = get_data(c.get("/api/rules"))
    check("规则卡六项齐全", rules and fields(rules, "slot_minutes", "max_duration_minutes", "buffer_minutes", "booking_window_days", "auto_release_minutes", "no_show_limit", "no_show_ban_days"))

    print("\n=== 契约：错误码一致性（前端靠 code 分支）===")
    e = envelope(c.post("/api/register", json={"student_id": "20240001", "name": "重名", "password": "x"}))
    check("重复注册 code=1017", e and e["code"] == 1017, str(e))

    print("\n" + "=" * 40)
    print(f"通过 {PASS} 项，失败 {FAIL} 项")
    print("=" * 40)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())

"""智能推荐场地（AI 模块）。

基于用户需求（人数、用途、时间、设施偏好）对空闲场地打分排序，
输出推荐结果和逐条理由，落库留痕供答辩解释。
"""
import json
from ..db import transaction
from .slot import has_conflict


# 用途关键词 → 场地类型权重
PURPOSE_TYPE_MAP = {
    "研讨": {"研讨间": 3, "自习室": 1, "活动室": 0},
    "讨论": {"研讨间": 3, "自习室": 1, "活动室": 0},
    "自习": {"自习室": 3, "研讨间": 1, "活动室": 0},
    "活动": {"活动室": 3, "研讨间": 1, "自习室": 0},
    "会议": {"研讨间": 3, "活动室": 1, "自习室": 0},
    "实验": {"实验室": 3, "研讨间": 0, "自习室": 0},
}

FACILITY_KEYWORDS = ["投影", "白板", "电源", "电脑", "隔音"]


def recommend(user_id, requirement, attendee_count=1, booking_date=None, start=None, end=None, top_n=3):
    """返回 (recommendations, err_code)。

    requirement: 用户自然语言需求，如 "20人小组研讨，需要白板，下午"
    """
    with transaction() as conn:
        venues = conn.execute("SELECT * FROM venues WHERE status='active'").fetchall()
        candidates = []
        for v in venues:
            score = 0
            reasons = []

            # 1. 容量匹配（硬约束优先）
            if attendee_count > v["capacity"]:
                continue
            cap_gap = v["capacity"] - attendee_count
            if cap_gap <= 5:
                score += 3
                reasons.append(f"容量{v['capacity']}人，与{attendee_count}人需求匹配度高")
            else:
                score += 1
                reasons.append(f"容量{v['capacity']}人，可容纳")

            # 2. 用途 → 场地类型
            for kw, weights in PURPOSE_TYPE_MAP.items():
                if kw in requirement:
                    w = weights.get(v["venue_type"], 0)
                    score += w
                    if w >= 3:
                        reasons.append(f"场地类型「{v['venue_type']}」契合「{kw}」用途")
                    break

            # 3. 设施偏好
            facilities = v["facilities"] or ""
            for kw in FACILITY_KEYWORDS:
                if kw in requirement and kw in facilities:
                    score += 2
                    reasons.append(f"配备{kw}")

            # 4. 时段空闲
            if booking_date:
                booked = conn.execute(
                    "SELECT start_time,end_time FROM bookings WHERE venue_id=? AND booking_date=? "
                    "AND status IN ('confirmed','checked_in','pending')", (v["id"], booking_date)
                ).fetchall()
                if start and end and has_conflict([(r["start_time"], r["end_time"]) for r in booked], start, end):
                    score -= 5
                    reasons.append("该时段已被占用（仍列出供改期参考）")
                else:
                    score += 2
                    reasons.append("目标时段空闲")

            candidates.append({
                "venue_id": v["id"], "venue_name": v["name"], "venue_type": v["venue_type"],
                "capacity": v["capacity"], "location": v["location"], "facilities": facilities,
                "score": score, "reasons": reasons,
            })

        candidates.sort(key=lambda x: (-x["score"], x["venue_id"]))
        top = candidates[:top_n]
        conn.execute(
            "INSERT INTO ai_recommend_logs (user_id,requirement,result_json) VALUES (?,?,?)",
            (user_id, requirement, json.dumps(top, ensure_ascii=False)),
        )
        return top, 0

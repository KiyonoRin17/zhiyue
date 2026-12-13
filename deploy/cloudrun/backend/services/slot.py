"""时段合法性校验与冲突判定。

六项规则卡参数全部在此实现，是业务约束的唯一判定入口。
"""
from datetime import datetime, date, timedelta
from .. import config


def _to_minutes(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _to_hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def validate_slot(booking_date, start, end, today=None):
    """校验时段合法性，返回 (ok, err_code)。

    顺序：跨天 → 前后关系 → 粒度 → 时长 → 预约窗口。
    """
    today = today or config.today_cn()
    try:
        d = date.fromisoformat(booking_date)
        s = _to_minutes(start)
        e = _to_minutes(end)
    except (ValueError, AttributeError):
        return False, config.ERR_GRANULARITY_MISMATCH

    # 跨天：结束时间不得小于等于开始时间（含跨到次日）
    if e <= s:
        return False, config.ERR_END_BEFORE_START
    if s < config.OPEN_HOUR * 60 or e > config.CLOSE_HOUR * 60:
        return False, config.ERR_CROSS_DAY_FORBIDDEN

    # 粒度：必须落在 30 分钟边界
    if s % config.SLOT_MINUTES != 0 or e % config.SLOT_MINUTES != 0:
        return False, config.ERR_GRANULARITY_MISMATCH
    if (e - s) % config.SLOT_MINUTES != 0:
        return False, config.ERR_GRANULARITY_MISMATCH

    # 时长
    if e - s > config.MAX_DURATION_MINUTES:
        return False, config.ERR_DURATION_EXCEEDED

    # 预约窗口：仅允许当日起 7 天内
    if d < today or d > today + timedelta(days=config.BOOKING_WINDOW_DAYS - 1):
        return False, config.ERR_OUT_OF_WINDOW

    # 当天已过去的时段不可预约（结束时刻 <= 当前北京时间视为已过去）
    if d == today:
        end_dt = datetime.strptime(f"{booking_date} {end}", "%Y-%m-%d %H:%M")
        if end_dt <= config.now_cn():
            return False, config.ERR_PAST_SLOT

    return True, config.ERR_OK


def has_conflict(existing_slots, start, end):
    """判断与已有预约是否冲突。

    existing_slots: [(start_hhmm, end_hhmm), ...] 已确认/已签到的预约
    冲突口径（规则卡第 3 项）：两段之间必须留至少 15 分钟间隔。
    即 new_start >= old_end + BUFFER 或 new_end + BUFFER <= old_start 才算不冲突。
    """
    ns, ne = _to_minutes(start), _to_minutes(end)
    buf = config.BUFFER_MINUTES
    for os_, oe in existing_slots:
        ostart, oend = _to_minutes(os_), _to_minutes(oe)
        if ns < oend + buf and ostart < ne + buf:
            return True
    return False


def generate_slots(date_str, start="08:00", end="22:00"):
    """生成某天的 30 分钟时段列表，供空档查询使用。"""
    slots = []
    cur = _to_minutes(start)
    stop = _to_minutes(end)
    while cur + config.SLOT_MINUTES <= stop:
        slots.append((_to_hhmm(cur), _to_hhmm(cur + config.SLOT_MINUTES)))
        cur += config.SLOT_MINUTES
    return slots

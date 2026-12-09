"""智约 · 全局配置与业务规则卡参数。

六项参数来自作业一《业务规则卡确认单》，学期内不得变更。
"""
import os

# ---------- 业务规则卡参数（锁定，不得修改） ----------
SLOT_MINUTES = 30          # 最小预约粒度：30 分钟
MAX_DURATION_MINUTES = 180  # 单次最长时长：3 小时
BUFFER_MINUTES = 15         # 相邻时段需间隔 15 分钟
BOOKING_WINDOW_DAYS = 7     # 提前预约窗口：7 天
AUTO_RELEASE_MINUTES = 15   # 未签到自动释放：15 分钟
NO_SHOW_LIMIT = 3           # 爽约停权：3 次
NO_SHOW_BAN_DAYS = 7        # 停 7 天

# ---------- 运行时配置 ----------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get("ZHIYUE_DB", os.path.join(BASE_DIR, "data", "zhiyue.db"))
SECRET_KEY = os.environ.get("ZHIYUE_SECRET", "zhiyue-dev-secret-change-me")
DEBUG = os.environ.get("ZHIYUE_DEBUG", "0") == "1"

# 开放时间（每天）
OPEN_HOUR = 8
CLOSE_HOUR = 22

# 角色
ROLE_STUDENT = "student"
ROLE_VENUE_ADMIN = "venue_admin"
ROLE_COLLEGE_ADMIN = "college_admin"
ROLES = (ROLE_STUDENT, ROLE_VENUE_ADMIN, ROLE_COLLEGE_ADMIN)

# 预约状态
STATUS_PENDING = "pending"      # 待审批（高值/特殊场地）
STATUS_CONFIRMED = "confirmed"  # 已确认，待签到
STATUS_CHECKED_IN = "checked_in"  # 已签到
STATUS_CANCELLED = "cancelled"  # 已取消
STATUS_RELEASED = "released"    # 未签到自动释放
STATUS_NO_SHOW = "no_show"      # 爽约
STATUS_COMPLETED = "completed"  # 已完成

# 错误码
ERR_OK = 0
ERR_END_BEFORE_START = 1001
ERR_GRANULARITY_MISMATCH = 1002
ERR_DURATION_EXCEEDED = 1003
ERR_CROSS_DAY_FORBIDDEN = 1004
ERR_SLOT_CONFLICT = 1005
ERR_OUT_OF_WINDOW = 1006
ERR_VENUE_CLOSED = 1007
ERR_VENUE_NOT_FOUND = 1008
ERR_BOOKING_NOT_FOUND = 1009
ERR_CHECKIN_TOO_EARLY = 1010
ERR_CHECKIN_TOO_LATE = 1011
ERR_ALREADY_CHECKED_IN = 1012
ERR_NOT_OWNER = 1013
ERR_PERMISSION_DENIED = 1014
ERR_BANNED = 1015
ERR_INVALID_CREDENTIALS = 1016
ERR_USER_EXISTS = 1017
ERR_BOOKING_NOT_CANCELLABLE = 1018

ERROR_MESSAGES = {
    ERR_END_BEFORE_START: "结束时间必须晚于开始时间",
    ERR_GRANULARITY_MISMATCH: "开始/结束时间必须落在 30 分钟边界上，且时长为 30 分钟整数倍",
    ERR_DURATION_EXCEEDED: "单次预约时长不得超过 3 小时",
    ERR_CROSS_DAY_FORBIDDEN: "预约不得跨天",
    ERR_SLOT_CONFLICT: "时段冲突：与已有预约重叠，或未留出 15 分钟间隔",
    ERR_OUT_OF_WINDOW: "超出提前预约窗口（7 天）",
    ERR_VENUE_CLOSED: "场地在该时段未开放",
    ERR_VENUE_NOT_FOUND: "场地不存在",
    ERR_BOOKING_NOT_FOUND: "预约记录不存在",
    ERR_CHECKIN_TOO_EARLY: "签到时间未到（预约开始前 15 分钟方可签到）",
    ERR_CHECKIN_TOO_LATE: "签到超时（预约开始后 15 分钟内须签到）",
    ERR_ALREADY_CHECKED_IN: "该预约已签到",
    ERR_NOT_OWNER: "只能操作自己的预约",
    ERR_PERMISSION_DENIED: "权限不足",
    ERR_BANNED: "账号处于爽约停权期，暂不可预约",
    ERR_INVALID_CREDENTIALS: "用户名或密码错误",
    ERR_USER_EXISTS: "学号已注册",
    ERR_BOOKING_NOT_CANCELLABLE: "该预约状态不可取消",
}

"""智约 · 全局配置与业务规则卡参数。

六项参数来自作业一《业务规则卡确认单》，学期内不得变更。
"""
import os
from datetime import datetime, timezone, timedelta as _timedelta

# 云容器通常为 UTC 时区，业务"当前时间"统一按北京时间(UTC+8)判断，避免时段规则错位
CN_TZ = timezone(_timedelta(hours=8))


def now_cn():
    """返回北京时间的可比较 datetime（去掉 tzinfo，便于与 naive 时段比较）。"""
    return datetime.now(CN_TZ).replace(tzinfo=None)


def today_cn():
    """返回北京时间的 date。"""
    return now_cn().date()

# ---------- 启动时自动加载 .env（零依赖，无 python-dotenv 也能用） ----------
def _load_dotenv(path):
    """读取 KEY=VALUE 形式的 .env，跳过注释与空行；已存在的环境变量不覆盖。"""
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8-sig") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key, val = key.strip(), val.strip()
            if key and key not in os.environ:
                os.environ[key] = val.strip('"').strip("'")

_load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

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

# 数据库类型：sqlite（本地默认） / mysql（云端） / pghttp（CloudBase PG over HTTP）
DB_TYPE = os.environ.get("ZHIYUE_DB_TYPE", "sqlite").strip().lower()
IS_MYSQL = DB_TYPE == "mysql"
IS_PGHTTP = DB_TYPE == "pghttp"

# CloudBase PG HTTP 访问（密钥只从环境变量读，仓库不留真实值）
CLOUDBASE_ENV_ID = os.environ.get("CLOUDBASE_ENV_ID", "")
# 云托管「API Key 设置」开关注入的变量名是 CLOUDBASE_APIKEY（无下划线），
# 手动配置用 CLOUDBASE_API_KEY，两者都兼容
CLOUDBASE_API_KEY = os.environ.get("CLOUDBASE_API_KEY", "") or os.environ.get("CLOUDBASE_APIKEY", "")

# SQLite 配置
DB_PATH = os.environ.get("ZHIYUE_DB", os.path.join(BASE_DIR, "data", "zhiyue.db"))

# MySQL 配置（密钥类一律从环境变量读，仓库里不留真实值）
MYSQL_HOST = os.environ.get("ZHIYUE_MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.environ.get("ZHIYUE_MYSQL_PORT", "3306"))
MYSQL_USER = os.environ.get("ZHIYUE_MYSQL_USER", "zhiyue")
MYSQL_PASSWORD = os.environ.get("ZHIYUE_MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.environ.get("ZHIYUE_MYSQL_DB", "zhiyue")
MYSQL_CHARSET = os.environ.get("ZHIYUE_MYSQL_CHARSET", "utf8mb4")

SECRET_KEY = os.environ.get("ZHIYUE_SECRET", "zhiyue-dev-secret-change-me")
DEBUG = os.environ.get("ZHIYUE_DEBUG", "0") == "1"

# 对象存储：local / cos（腾讯云）/ oss（阿里云）
STORAGE_TYPE = os.environ.get("ZHIYUE_STORAGE", "local").strip().lower()
STORAGE_LOCAL_DIR = os.environ.get("ZHIYUE_STORAGE_DIR", os.path.join(BASE_DIR, "data", "uploads"))
STORAGE_BASE_URL = os.environ.get("ZHIYUE_STORAGE_BASE_URL", "")  # 本地对外访问前缀
COS_BUCKET = os.environ.get("ZHIYUE_COS_BUCKET", "")
COS_REGION = os.environ.get("ZHIYUE_COS_REGION", "ap-guangzhou")
COS_SECRET_ID = os.environ.get("ZHIYUE_COS_SECRET_ID", "")
COS_SECRET_KEY = os.environ.get("ZHIYUE_COS_SECRET_KEY", "")
OSS_BUCKET = os.environ.get("ZHIYUE_OSS_BUCKET", "")
OSS_REGION = os.environ.get("ZHIYUE_OSS_REGION", "oss-cn-hangzhou")
OSS_ACCESS_KEY_ID = os.environ.get("ZHIYUE_OSS_ACCESS_KEY_ID", "")
OSS_ACCESS_KEY_SECRET = os.environ.get("ZHIYUE_OSS_ACCESS_KEY_SECRET", "")
OSS_URL_EXPIRE = int(os.environ.get("ZHIYUE_OSS_URL_EXPIRE", str(7 * 24 * 3600)))  # 签名 URL 有效期：默认 7 天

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
ERR_UPLOAD_FAILED = 1019
ERR_PAST_SLOT = 1021        # 当天已过去的时段不可预约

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
    ERR_UPLOAD_FAILED: "文件上传失败",
    ERR_PAST_SLOT: "该时段已过去，不能预约",
}

"""数据库初始化与连接管理（SQLite / MySQL 双方言）。

本地默认 SQLite（零配置），云端设 ZHIYUE_DB_TYPE=mysql 切换到 MySQL。
业务层统一用 conn.execute(sql, args) + 行对象支持 row["col"] / dict(row)，
两套数据库对上层接口完全一致。对应作业二《数据库设计说明》、作业三《部署文档》。
"""
import os
from contextlib import contextmanager
from . import config

# ---------------- SQLite DDL ----------------
SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS venues (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT    NOT NULL UNIQUE,
    name            TEXT    NOT NULL,
    venue_type      TEXT    NOT NULL,
    capacity        INTEGER NOT NULL,
    location        TEXT    NOT NULL,
    facilities      TEXT    DEFAULT '',
    need_approval   INTEGER NOT NULL DEFAULT 0,
    open_hour       INTEGER NOT NULL DEFAULT 8,
    close_hour      INTEGER NOT NULL DEFAULT 22,
    status          TEXT    NOT NULL DEFAULT 'active',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id      TEXT    NOT NULL UNIQUE,
    name            TEXT    NOT NULL,
    password_hash   TEXT    NOT NULL,
    role            TEXT    NOT NULL DEFAULT 'student',
    college         TEXT    DEFAULT '',
    managed_venue_id INTEGER,
    credit_score    INTEGER NOT NULL DEFAULT 100,
    no_show_count   INTEGER NOT NULL DEFAULT 0,
    banned_until    TEXT    DEFAULT NULL,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (managed_venue_id) REFERENCES venues(id)
);
CREATE TABLE IF NOT EXISTS venue_slots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    venue_id        INTEGER NOT NULL,
    weekday         INTEGER NOT NULL,
    start_time      TEXT    NOT NULL,
    end_time        TEXT    NOT NULL,
    FOREIGN KEY (venue_id) REFERENCES venues(id) ON DELETE CASCADE,
    UNIQUE (venue_id, weekday, start_time, end_time)
);
CREATE TABLE IF NOT EXISTS bookings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_no      TEXT    NOT NULL UNIQUE,
    user_id         INTEGER NOT NULL,
    venue_id        INTEGER NOT NULL,
    booking_date    TEXT    NOT NULL,
    start_time      TEXT    NOT NULL,
    end_time        TEXT    NOT NULL,
    purpose         TEXT    DEFAULT '',
    attendee_count  INTEGER DEFAULT 1,
    status          TEXT    NOT NULL DEFAULT 'confirmed',
    checkin_code    TEXT    NOT NULL,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    decided_at      TEXT    DEFAULT NULL,
    decided_by      INTEGER DEFAULT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (venue_id) REFERENCES venues(id),
    FOREIGN KEY (decided_by) REFERENCES users(id)
);
CREATE INDEX IF NOT EXISTS idx_booking_venue_date ON bookings(venue_id, booking_date, status);
CREATE INDEX IF NOT EXISTS idx_booking_user       ON bookings(user_id, status);
CREATE INDEX IF NOT EXISTS idx_booking_code       ON bookings(checkin_code);
CREATE TABLE IF NOT EXISTS checkins (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id      INTEGER NOT NULL UNIQUE,
    user_id         INTEGER NOT NULL,
    checkin_time    TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    method          TEXT    NOT NULL DEFAULT 'qr',
    photo_url       TEXT    DEFAULT '',
    FOREIGN KEY (booking_id) REFERENCES bookings(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS credit_events (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    booking_id      INTEGER,
    event_type      TEXT    NOT NULL,
    delta           INTEGER NOT NULL DEFAULT 0,
    note            TEXT    DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (booking_id) REFERENCES bookings(id)
);
CREATE INDEX IF NOT EXISTS idx_credit_user ON credit_events(user_id, created_at);
CREATE TABLE IF NOT EXISTS ai_recommend_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    requirement     TEXT    NOT NULL,
    result_json     TEXT    NOT NULL,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
"""

# ---------------- MySQL DDL ----------------
# 注意：MySQL 不允许 TEXT 直接建 UNIQUE/带默认值，短文本一律 VARCHAR；
#       建表顺序保证被引用的表先存在（SQLite 允许前向引用，MySQL 不允许）。
SCHEMA_MYSQL = """
CREATE TABLE IF NOT EXISTS venues (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    code            VARCHAR(32)  NOT NULL UNIQUE,
    name            VARCHAR(128) NOT NULL,
    venue_type      VARCHAR(32)  NOT NULL,
    capacity        INT          NOT NULL,
    location        VARCHAR(255) NOT NULL,
    facilities      VARCHAR(255) DEFAULT '',
    need_approval   TINYINT      NOT NULL DEFAULT 0,
    open_hour       INT          NOT NULL DEFAULT 8,
    close_hour      INT          NOT NULL DEFAULT 22,
    status          VARCHAR(20)  NOT NULL DEFAULT 'active',
    created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS users (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    student_id      VARCHAR(32)  NOT NULL UNIQUE,
    name            VARCHAR(64)  NOT NULL,
    password_hash   VARCHAR(128) NOT NULL,
    role            VARCHAR(32)  NOT NULL DEFAULT 'student',
    college         VARCHAR(64)  DEFAULT '',
    managed_venue_id INT,
    credit_score    INT          NOT NULL DEFAULT 100,
    no_show_count   INT          NOT NULL DEFAULT 0,
    banned_until    VARCHAR(10)  DEFAULT NULL,
    created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (managed_venue_id) REFERENCES venues(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS venue_slots (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    venue_id        INT          NOT NULL,
    weekday         TINYINT      NOT NULL,
    start_time      VARCHAR(5)   NOT NULL,
    end_time        VARCHAR(5)   NOT NULL,
    UNIQUE KEY uq_venue_slot (venue_id, weekday, start_time, end_time),
    FOREIGN KEY (venue_id) REFERENCES venues(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS bookings (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    booking_no      VARCHAR(64)  NOT NULL UNIQUE,
    user_id         INT          NOT NULL,
    venue_id        INT          NOT NULL,
    booking_date    VARCHAR(10)  NOT NULL,
    start_time      VARCHAR(5)   NOT NULL,
    end_time        VARCHAR(5)   NOT NULL,
    purpose         VARCHAR(255) DEFAULT '',
    attendee_count  INT          DEFAULT 1,
    status          VARCHAR(20)  NOT NULL DEFAULT 'confirmed',
    checkin_code    VARCHAR(64)  NOT NULL,
    created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at      VARCHAR(20)  DEFAULT NULL,
    decided_by      INT          DEFAULT NULL,
    KEY idx_booking_venue_date (venue_id, booking_date, status),
    KEY idx_booking_user (user_id, status),
    KEY idx_booking_code (checkin_code),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (venue_id) REFERENCES venues(id),
    FOREIGN KEY (decided_by) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS checkins (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    booking_id      INT          NOT NULL UNIQUE,
    user_id         INT          NOT NULL,
    checkin_time    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    method          VARCHAR(16)  NOT NULL DEFAULT 'qr',
    photo_url       VARCHAR(1024) DEFAULT '',
    FOREIGN KEY (booking_id) REFERENCES bookings(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS credit_events (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    user_id         INT          NOT NULL,
    booking_id      INT,
    event_type      VARCHAR(32)  NOT NULL,
    delta           INT          NOT NULL DEFAULT 0,
    note            VARCHAR(255) DEFAULT '',
    created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_credit_user (user_id, created_at),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (booking_id) REFERENCES bookings(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS ai_recommend_logs (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    user_id         INT          NOT NULL,
    requirement     TEXT         NOT NULL,
    result_json     TEXT         NOT NULL,
    created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""


class Connection:
    """统一连接包装：屏蔽 sqlite3 / pymysql 的差异，对上层提供相同接口。"""

    def __init__(self, raw):
        self._raw = raw

    def execute(self, sql, args=()):
        if config.IS_MYSQL:
            cur = self._raw.cursor()
            cur.execute(sql, args)
            return cur  # 调用方 fetchone/fetchall，游标随对象回收
        return self._raw.execute(sql, args)

    def commit(self):
        self._raw.commit()

    def rollback(self):
        self._raw.rollback()

    def close(self):
        self._raw.close()


def get_connection():
    if config.IS_PGHTTP:
        from .pghttp import PGHTTPConnection
        return PGHTTPConnection()
    if config.IS_MYSQL:
        try:
            import pymysql
        except ImportError:
            raise RuntimeError("MySQL 模式需要 pymysql：pip install pymysql")
        raw = pymysql.connect(
            host=config.MYSQL_HOST, port=config.MYSQL_PORT,
            user=config.MYSQL_USER, password=config.MYSQL_PASSWORD,
            database=config.MYSQL_DATABASE, charset=config.MYSQL_CHARSET,
            cursorclass=pymysql.cursors.DictCursor, autocommit=False,
        )
        return Connection(raw)
    import sqlite3
    raw = sqlite3.connect(config.DB_PATH, timeout=10)
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    return Connection(raw)


@contextmanager
def transaction():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_column(conn, table, column, coldef):
    """幂等加列：列已存在则忽略（兼容老数据库升级）。"""
    try:
        if config.IS_MYSQL:
            cols = [r[0] for r in conn.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema=%s AND table_name=%s", (config.MYSQL_DATABASE, table)
            ).fetchall()]
            if column not in cols:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {coldef}")
        else:
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
            if column not in cols:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {coldef}")
    except Exception:
        pass  # 并发或已存在时忽略


def _seed_pghttp(conn):
    """pghttp 模式首次灌演示数据（云端 PG 空库时）。数据口径与 app.seed 一致。"""
    import hashlib
    # 演示密码统一为 123456，与 app.py / seed_demo.py 保持一致（评审期间不修改）
    pw = "123456"
    hpw = hashlib.sha256(("zhiyue:" + pw).encode()).hexdigest()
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
                "INSERT OR IGNORE INTO venue_slots (venue_id,weekday,start_time,end_time) VALUES (?,?,?,?)",
                (vid, wd, "08:00", "22:00"),
            )
    users = [
        ("20240001", "张三", config.ROLE_STUDENT, "软件工程", None),
        ("20240002", "李四", config.ROLE_STUDENT, "计算机科学", None),
        ("T001", "赵管理员", config.ROLE_VENUE_ADMIN, "图书馆", 1),
        ("ADMIN", "学院管理员", config.ROLE_COLLEGE_ADMIN, "学院", None),
    ]
    for sid, name, role, college, vid in users:
        conn.execute(
            "INSERT INTO users (student_id,name,password_hash,role,college,managed_venue_id) VALUES (?,?,?,?,?,?)",
            (sid, name, hpw, role, college, vid),
        )
    # 历史预约 10 条（作业三：演示时页面不为空），与 app.py::seed / seed_demo.py 口径一致
    from datetime import date, timedelta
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


def init_db(force=False):
    """建表。SQLite 会自动建 data 目录；MySQL 需提前建好数据库。
    pghttp 模式：表结构由 scripts/pg_setup.py 在云端创建，这里只灌演示数据。"""
    if config.IS_PGHTTP:
        # 云端表已由 pg_setup.py 建好；若为空则写入演示数据。
        conn = get_connection()
        try:
            if not conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]:
                _seed_pghttp(conn)
        finally:
            conn.close()
        return f"cloudbase-pg://{config.CLOUDBASE_ENV_ID}"
    if config.IS_MYSQL:
        if force:
            raise RuntimeError("MySQL 模式不支持 force 重建，请手动 DROP DATABASE 后重建")
        conn = get_connection()
        try:
            for stmt in SCHEMA_MYSQL.split(";"):
                if stmt.strip():
                    conn.execute(stmt)
            _ensure_column(conn, "checkins", "photo_url", "VARCHAR(1024) DEFAULT ''")
            conn.commit()
        finally:
            conn.close()
        return f"mysql://{config.MYSQL_USER}@{config.MYSQL_HOST}:{config.MYSQL_PORT}/{config.MYSQL_DATABASE}"

    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    if force and os.path.exists(config.DB_PATH):
        os.remove(config.DB_PATH)
    conn = get_connection()
    try:
        for stmt in SCHEMA_SQLITE.split(";"):
            if stmt.strip():
                conn.execute(stmt)
        _ensure_column(conn, "checkins", "photo_url", "TEXT")
        conn.commit()
    finally:
        conn.close()
    return config.DB_PATH


# 供业务层使用的方言常量（避免在 SQL 里散落 SQLite 专有语法）
INSERT_IGNORE = "INSERT IGNORE" if config.IS_MYSQL else "INSERT OR IGNORE"


def now_str():
    """返回当前时间的 SQL 参数值（跨库通用，格式 YYYY-MM-DD HH:MM:SS）。"""
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


if __name__ == "__main__":
    print("数据库初始化完成:", init_db())

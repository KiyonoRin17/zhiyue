"""SQLite 数据库初始化与连接管理。

表结构设计对应作业二《数据库设计说明》：
users / venues / venue_slots / bookings / checkins / credit_events / ai_recommend_logs
"""
import sqlite3
import os
from contextlib import contextmanager
from . import config

SCHEMA = """
PRAGMA foreign_keys = ON;

-- 用户表
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id      TEXT    NOT NULL UNIQUE,          -- 学号（登录名）
    name            TEXT    NOT NULL,
    password_hash   TEXT    NOT NULL,
    role            TEXT    NOT NULL DEFAULT 'student',
    college         TEXT    DEFAULT '',
    managed_venue_id INTEGER,                         -- 场地管理员负责的场地
    credit_score    INTEGER NOT NULL DEFAULT 100,
    no_show_count   INTEGER NOT NULL DEFAULT 0,
    banned_until    TEXT    DEFAULT NULL,             -- 停权截止日期 YYYY-MM-DD
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (managed_venue_id) REFERENCES venues(id)
);

-- 场地表
CREATE TABLE IF NOT EXISTS venues (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT    NOT NULL UNIQUE,
    name            TEXT    NOT NULL,
    venue_type      TEXT    NOT NULL,                 -- 研讨间/自习室/活动室/实验室
    capacity        INTEGER NOT NULL,
    location        TEXT    NOT NULL,
    facilities      TEXT    DEFAULT '',               -- 逗号分隔：投影/白板/电源
    need_approval   INTEGER NOT NULL DEFAULT 0,       -- 是否需审批
    open_hour       INTEGER NOT NULL DEFAULT 8,
    close_hour      INTEGER NOT NULL DEFAULT 22,
    status          TEXT    NOT NULL DEFAULT 'active',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- 场地开放时段模板（按星期几）
CREATE TABLE IF NOT EXISTS venue_slots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    venue_id        INTEGER NOT NULL,
    weekday         INTEGER NOT NULL,                 -- 0=周一 ... 6=周日
    start_time      TEXT    NOT NULL,                 -- HH:MM
    end_time        TEXT    NOT NULL,
    FOREIGN KEY (venue_id) REFERENCES venues(id) ON DELETE CASCADE,
    UNIQUE (venue_id, weekday, start_time, end_time)
);

-- 预约表
CREATE TABLE IF NOT EXISTS bookings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_no      TEXT    NOT NULL UNIQUE,          -- 预约单号
    user_id         INTEGER NOT NULL,
    venue_id        INTEGER NOT NULL,
    booking_date    TEXT    NOT NULL,                 -- YYYY-MM-DD
    start_time      TEXT    NOT NULL,                 -- HH:MM
    end_time        TEXT    NOT NULL,
    purpose         TEXT    DEFAULT '',
    attendee_count  INTEGER DEFAULT 1,
    status          TEXT    NOT NULL DEFAULT 'confirmed',
    checkin_code    TEXT    NOT NULL,                 -- 签到二维码内容
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    decided_at      TEXT    DEFAULT NULL,             -- 审批时间
    decided_by      INTEGER DEFAULT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (venue_id) REFERENCES venues(id),
    FOREIGN KEY (decided_by) REFERENCES users(id)
);

-- 索引：按场地+日期查空档；按用户查我的预约；按单号查
CREATE INDEX IF NOT EXISTS idx_booking_venue_date ON bookings(venue_id, booking_date, status);
CREATE INDEX IF NOT EXISTS idx_booking_user       ON bookings(user_id, status);
CREATE INDEX IF NOT EXISTS idx_booking_code       ON bookings(checkin_code);

-- 签到记录表
CREATE TABLE IF NOT EXISTS checkins (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id      INTEGER NOT NULL UNIQUE,          -- 一单只签一次
    user_id         INTEGER NOT NULL,
    checkin_time    TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    method          TEXT    NOT NULL DEFAULT 'qr',    -- qr / manual
    FOREIGN KEY (booking_id) REFERENCES bookings(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- 信用事件表（爽约、取消、申诉等留痕）
CREATE TABLE IF NOT EXISTS credit_events (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    booking_id      INTEGER,
    event_type      TEXT    NOT NULL,                 -- no_show / cancel / appeal_ok / manual
    delta           INTEGER NOT NULL DEFAULT 0,       -- 信用分变化
    note            TEXT    DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (booking_id) REFERENCES bookings(id)
);
CREATE INDEX IF NOT EXISTS idx_credit_user ON credit_events(user_id, created_at);

-- AI 推荐日志（系统内 AI 模块的调用留痕）
CREATE TABLE IF NOT EXISTS ai_recommend_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    requirement     TEXT    NOT NULL,                 -- 用户需求原文
    result_json     TEXT    NOT NULL,                 -- 推荐结果 JSON
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
"""


def get_connection():
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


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


def init_db(force=False):
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    if force and os.path.exists(config.DB_PATH):
        os.remove(config.DB_PATH)
    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
    return config.DB_PATH


if __name__ == "__main__":
    path = init_db()
    print("数据库初始化完成:", path)

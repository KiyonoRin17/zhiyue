# 智约 · 数据库设计说明

> 作业二交付物 · DBMS：SQLite 3（零配置、免安装，适合课程演示；SQL 语法可平滑迁移 MySQL/PostgreSQL）。
> 数据库文件：`data/zhiyue.db`，首次启动由 `backend/db.py` 自动建表并写入种子数据。

## 一、E-R 关系概述

```
users(用户) 1 ──── N bookings(预约) N ──── 1 venues(场地)
    │                    │                      │
    │ 1 ── N credit_events        1 ── N venue_slots(开放时段模板)
    │                    │
    │                    │ 1 ── 1 checkins(签到)
    │                    │
    └── 1 ── N ai_recommend_logs(推荐留痕)
```

- 一个用户可有多条预约、多条信用事件、多条 AI 推荐记录
- 一个场地有多个开放时段模板、多条预约
- 一条预约最多对应一条签到记录（一单只签一次，`booking_id` 唯一）

## 二、表结构

### 2.1 users 用户表

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PK, AUTO | 用户 ID |
| student_id | TEXT | NOT NULL, UNIQUE | 学号/工号，登录名 |
| name | TEXT | NOT NULL | 姓名 |
| password_hash | TEXT | NOT NULL | SHA-256 加盐哈希 |
| role | TEXT | NOT NULL | student / venue_admin / college_admin |
| college | TEXT | | 所属学院 |
| managed_venue_id | INTEGER | FK→venues | 场地管理员负责的场地 |
| credit_score | INTEGER | DEFAULT 100 | 信用分 |
| no_show_count | INTEGER | DEFAULT 0 | 累计爽约次数（停权后清零） |
| banned_until | TEXT | | 停权截止日期 YYYY-MM-DD |
| created_at | TEXT | DEFAULT now | 创建时间 |

### 2.2 venues 场地表

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PK | 场地 ID |
| code | TEXT | NOT NULL, UNIQUE | 场地编号，如 A101 |
| name | TEXT | NOT NULL | 场地名称 |
| venue_type | TEXT | NOT NULL | 研讨间/自习室/活动室/实验室 |
| capacity | INTEGER | NOT NULL | 容纳人数 |
| location | TEXT | NOT NULL | 位置 |
| facilities | TEXT | | 设施，逗号分隔 |
| need_approval | INTEGER | DEFAULT 0 | 1=预约需审批 |
| open_hour / close_hour | INTEGER | DEFAULT 8/22 | 每日开放时段 |
| status | TEXT | DEFAULT active | active/disabled |
| created_at | TEXT | DEFAULT now | 创建时间 |

### 2.3 venue_slots 开放时段模板表

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PK | |
| venue_id | INTEGER | FK→venues, ON DELETE CASCADE | 场地 |
| weekday | INTEGER | NOT NULL | 0=周一 … 6=周日 |
| start_time / end_time | TEXT | NOT NULL | HH:MM |
| — | UNIQUE | (venue_id, weekday, start_time, end_time) | 防重复模板 |

### 2.4 bookings 预约表（核心）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PK | 预约 ID |
| booking_no | TEXT | NOT NULL, UNIQUE | 预约单号 ZY+时间戳+随机码 |
| user_id | INTEGER | FK→users | 预约人 |
| venue_id | INTEGER | FK→venues | 场地 |
| booking_date | TEXT | NOT NULL | YYYY-MM-DD |
| start_time / end_time | TEXT | NOT NULL | HH:MM，30 分钟边界 |
| purpose | TEXT | | 用途 |
| attendee_count | INTEGER | DEFAULT 1 | 人数 |
| status | TEXT | DEFAULT confirmed | 见下方取值说明 |
| checkin_code | TEXT | NOT NULL | 签到码（随机 token） |
| created_at | TEXT | DEFAULT now | 下单时间 |
| decided_at / decided_by | TEXT / INTEGER | FK→users | 审批时间与审批人 |

### 2.5 checkins 签到表

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PK | |
| booking_id | INTEGER | FK→bookings, UNIQUE | 一单只签一次 |
| user_id | INTEGER | FK→users | 签到人 |
| checkin_time | TEXT | DEFAULT now | 签到时间 |
| method | TEXT | DEFAULT qr | qr 扫码 / manual 手动 |

### 2.6 credit_events 信用事件表

| 字段 | 类型 | 说明 |
|---|---|---|
| id | INTEGER PK | |
| user_id | INTEGER FK→users | 用户 |
| booking_id | INTEGER FK→bookings | 关联预约 |
| event_type | TEXT | no_show / cancel / appeal_ok / manual |
| delta | INTEGER | 信用分变化（爽约 -10） |
| note | TEXT | 说明 |
| created_at | TEXT DEFAULT now | 时间 |

### 2.7 ai_recommend_logs AI 推荐日志表

| 字段 | 类型 | 说明 |
|---|---|---|
| id | INTEGER PK | |
| user_id | INTEGER FK→users | 请求用户 |
| requirement | TEXT | 自然语言需求原文 |
| result_json | TEXT | 推荐结果 JSON（含分数与理由） |
| created_at | TEXT DEFAULT now | 时间 |

## 三、索引设计

| 索引名 | 表 | 字段 | 用途 |
|---|---|---|---|
| idx_booking_venue_date | bookings | (venue_id, booking_date, status) | 空档查询按场地+日期+状态过滤，是冲突判定的主查询路径 |
| idx_booking_user | bookings | (user_id, status) | 「我的预约」列表 |
| idx_booking_code | bookings | (checkin_code) | 扫码签到按码定位预约 |
| idx_credit_user | credit_events | (user_id, created_at) | 信用分变动历史 |
| UNIQUE (venue_id, weekday, start_time, end_time) | venue_slots | — | 业务约束兼索引 |
| UNIQUE student_id / code / booking_no | users / bookings | — | 唯一性约束兼索引 |

**为什么这样建索引**：空档查询是最高频操作，每次预约都要按 `venue_id + booking_date + status` 扫描同场地当天的有效预约，复合索引把这个查询从全表扫描降为索引范围扫描。签到码建索引让扫码签到 O(log n) 定位。

## 四、关键字段取值说明

### 4.1 bookings.status 状态机

```
                    ┌─ 审批通过 ──→ confirmed
pending(待审批) ────┤
                    └─ 审批驳回 ──→ cancelled

confirmed(待签到) ──┬─ 按时签到 ──→ checked_in ──→ completed
                    ├─ 超时未签 ──→ released（自动释放，记爽约）
                    ├─ 手动取消 ──→ cancelled
                    └─ 签到超时 ──→ no_show（记爽约）

released / no_show：释放时段并扣信用分，累计 3 次触发停权 7 天
```

### 4.2 users.role 角色与数据范围

| 角色 | 数据范围 |
|---|---|
| student | 仅自己的预约与信用分 |
| venue_admin | 仅 managed_venue_id 指定场地的预约与统计 |
| college_admin | 全院数据 |

### 4.3 时间字段格式

- 日期：`YYYY-MM-DD`（SQLite 文本按字典序比较即时间序）
- 时刻：`HH:MM` 24 小时制，均为 30 分钟边界（00/30）
- 时间戳：`datetime('now','localtime')` 生成 `YYYY-MM-DD HH:MM:SS`

## 五、事务与并发说明

- 下单、签到、取消、审批、爽约处理全部包在 `db.transaction()` 上下文管理器中，异常自动回滚。
- SQLite 连接超时 10 秒，`PRAGMA foreign_keys = ON` 保证外键约束生效。
- 并发下单的冲突判定在同一事务内完成「查询已有预约 → 校验冲突 → 插入」，避免超卖。
- 自动释放由后台线程每 30 秒执行一次，与用户请求共用事务机制。

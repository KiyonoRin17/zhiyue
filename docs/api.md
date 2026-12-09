# 智约 · 接口文档

> 作业二交付物 · 覆盖预约、查询、签到、取消、统计五组核心接口，以及认证、审批、AI 推荐、规则卡等辅助接口。
> 基础地址：`http://127.0.0.1:5000`　所有响应均为 JSON。

## 通用约定

**请求**：`POST` 接口使用 `Content-Type: application/json`，GET 接口参数走 query string。

**响应结构**：

```json
{ "code": 0, "message": "ok", "data": { ... } }
```

`code = 0` 表示成功；非 0 表示业务错误，HTTP 状态码 400。

## 一、认证接口

### POST /api/login — 登录

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| student_id | string | 是 | 学号/工号 |
| password | string | 是 | 密码（演示均为 123456） |

请求：
```json
{ "student_id": "20240001", "password": "123456" }
```

响应：
```json
{ "code": 0, "message": "ok", "data": {
  "id": 1, "student_id": "20240001", "name": "张三", "role": "student",
  "credit_score": 100, "no_show_count": 0, "banned_until": null, "managed_venue_id": null
}}
```

### POST /api/register — 注册学生

参数：`student_id`、`name`、`password`、`college`（可选）。成功返回用户简要信息。

## 二、查询接口

### GET /api/venues — 场地列表

无参数。返回全部启用场地，含 `id/code/name/venue_type/capacity/location/facilities/need_approval`。

### GET /api/availability — 空档查询 ★查询组

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| venue_id | int | 是 | 场地 ID |
| date | string | 否 | 日期 `YYYY-MM-DD`，默认今天 |

响应：
```json
{ "code": 0, "data": {
  "venue_id": 1, "date": "2026-12-10",
  "slots": [
    { "start": "08:00", "end": "08:30", "available": true },
    { "start": "08:30", "end": "09:00", "available": false }
  ]
}}
```

说明：按 30 分钟粒度生成时段；`available=false` 表示该时段与已有预约重叠**或间隔不足 15 分钟**。

> **规则卡两参数的组合效应（答辩重点）**：粒度 30 分钟 + 间隔 15 分钟同时生效时，
> 10:00-11:00 已被占用的情况下，11:00-11:30 因无间隔被判冲突；11:15 虽满足 15 分钟间隔，
> 但不落在 30 分钟边界，下单会返回 `1002`；最早可预约的是 **11:30**。
> 即两项参数叠加后，实际相邻预约之间至少空出 30 分钟。测试脚本已覆盖这三种情况。

### GET /api/bookings — 我的预约

| 参数 | 类型 | 说明 |
|---|---|---|
| user_id | int | 用户 ID（来自登录响应） |

返回预约数组，含 `booking_no/venue_name/booking_date/start_time/end_time/status/checkin_code`。

## 三、预约接口

### POST /api/bookings — 预约下单 ★预约组

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| user_id | int | 是 | 用户 ID |
| venue_id | int | 是 | 场地 ID |
| date | string | 是 | `YYYY-MM-DD`，须在今日起 7 天内 |
| start | string | 是 | `HH:MM`，须落在 30 分钟边界 |
| end | string | 是 | `HH:MM`，须落在 30 分钟边界 |
| purpose | string | 否 | 用途 |
| attendee_count | int | 否 | 人数，默认 1，不得超过场地容量 |

请求：
```json
{ "user_id": 1, "venue_id": 1, "date": "2026-12-10", "start": "09:00", "end": "10:00", "purpose": "小组研讨", "attendee_count": 6 }
```

响应：
```json
{ "code": 0, "data": {
  "id": 1, "booking_no": "ZY20261209190538C506",
  "user_id": 1, "venue_id": 1, "booking_date": "2026-12-10",
  "start_time": "09:00", "end_time": "10:00",
  "status": "confirmed", "checkin_code": "UkGSTYtdggPEnVOj"
}}
```

**下单校验顺序**（对应规则卡六项参数）：
1. 跨天/开放时间 → `1004`
2. 结束早于开始 → `1001`
3. 30 分钟粒度 → `1002`
4. 时长超 3 小时 → `1003`
5. 超 7 天窗口 → `1006`
6. 与已有预约冲突（含 15 分钟间隔）→ `1005`
7. 爽约停权期 → `1015`

### POST /api/bookings/{id}/approve — 审批（管理端）

参数：`admin_id`、`approve`（true 通过 / false 驳回）。场地管理员只能审批自己负责的场地。

## 四、签到接口

### POST /api/checkin — 扫码签到 ★签到组

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| booking_id | int | 是 | 预约 ID |
| user_id | int | 是 | 用户 ID |
| code | string | 否 | 签到码（不传则按 manual 手动签到） |

请求：
```json
{ "booking_id": 1, "user_id": 1, "code": "UkGSTYtdggPEnVOj" }
```

响应：状态码 `confirmed` → `checked_in` 的预约对象。

签到窗口：预约开始前 15 分钟 ～ 开始后 15 分钟。
- 早于窗口 → `1010 ERR_CHECKIN_TOO_EARLY`
- 晚于窗口（且未自动释放）→ `1011 ERR_CHECKIN_TOO_LATE`，并记爽约
- 重复签到 → `1012`

### POST /api/auto-release — 触发自动释放

无参数。扫描所有 `confirmed` 状态且超过开始时间 15 分钟的预约，置为 `released` 并记爽约。后台线程每 30 秒自动执行一次，此接口供演示手动触发。

响应：`{ "code": 0, "data": { "released": 2 } }`

## 五、取消接口

### POST /api/bookings/{id}/cancel — 取消预约 ★取消组

| 参数 | 类型 | 说明 |
|---|---|---|
| user_id | int | 用户 ID（校验是否本人） |

请求路径示例：`POST /api/bookings/1/cancel`，body：`{ "user_id": 1 }`

响应：状态变为 `cancelled` 的预约对象。只有 `confirmed` / `pending` 状态可取消，其他状态返回 `1018`。

## 六、统计接口

### GET /api/stats/utilization — 利用率统计 ★统计组

| 参数 | 类型 | 说明 |
|---|---|---|
| venue_id | int | 可选，指定场地 |
| days | int | 统计天数，默认 7 |

响应：
```json
{ "code": 0, "data": [
  { "venue_id": 1, "venue_name": "静研研讨间", "used_slots": 12,
    "total_slots": 196, "utilization": 6.12 }
]}
```

### GET /api/stats/no-show — 爽约名单

返回 `student_id/name/no_show_count/credit_score/banned_until`。

### GET /api/stats/pending — 待审批列表

返回待审批预约，含申请人姓名与场地名称。

## 七、AI 推荐接口

### POST /api/recommend — 智能推荐场地

| 参数 | 类型 | 说明 |
|---|---|---|
| user_id | int | 用户 ID |
| requirement | string | 自然语言需求，如「8 人研讨，需要白板」 |
| attendee_count | int | 人数 |
| date / start / end | string | 可选目标时段 |

请求：
```json
{ "user_id": 1, "requirement": "8 人小组研讨，需要白板", "attendee_count": 8, "date": "2026-12-10", "start": "14:00", "end": "15:00" }
```

响应：
```json
{ "code": 0, "data": [
  { "venue_id": 1, "venue_name": "静研研讨间", "venue_type": "研讨间",
    "capacity": 8, "location": "图书馆 1F", "score": 10,
    "reasons": ["容量8人，与8人需求匹配度高", "场地类型「研讨间」契合「研讨」用途", "配备白板", "目标时段空闲"] }
]}
```

打分维度：容量匹配（+3/+1）、用途→类型（+3）、设施关键词（+2）、时段空闲（+2/-5）。每次调用写入 `ai_recommend_logs` 留痕。

## 八、其他接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/rules` | 返回六项规则卡参数，供前端展示与答辩解释 |
| GET | `/api/health` | 健康检查 |

## 九、错误码表

| code | 常量 | 含义 |
|---|---|---|
| 0 | ERR_OK | 成功 |
| 1001 | ERR_END_BEFORE_START | 结束时间必须晚于开始时间 |
| 1002 | ERR_GRANULARITY_MISMATCH | 时间不在 30 分钟边界或时长非整数倍 |
| 1003 | ERR_DURATION_EXCEEDED | 单次时长超过 3 小时 |
| 1004 | ERR_CROSS_DAY_FORBIDDEN | 跨天或超出开放时间 |
| 1005 | ERR_SLOT_CONFLICT | 时段冲突（含 15 分钟间隔） |
| 1006 | ERR_OUT_OF_WINDOW | 超出 7 天预约窗口 |
| 1007 | ERR_VENUE_CLOSED | 场地未开放或人数超容量 |
| 1008 | ERR_VENUE_NOT_FOUND | 场地不存在 |
| 1009 | ERR_BOOKING_NOT_FOUND | 预约不存在 |
| 1010 | ERR_CHECKIN_TOO_EARLY | 签到过早 |
| 1011 | ERR_CHECKIN_TOO_LATE | 签到超时 |
| 1012 | ERR_ALREADY_CHECKED_IN | 重复签到 |
| 1013 | ERR_NOT_OWNER | 非本人预约 |
| 1014 | ERR_PERMISSION_DENIED | 权限不足 |
| 1015 | ERR_BANNED | 爽约停权中 |
| 1016 | ERR_INVALID_CREDENTIALS | 账号密码错误或签到码错误 |
| 1017 | ERR_USER_EXISTS | 学号已注册 |
| 1018 | ERR_BOOKING_NOT_CANCELLABLE | 当前状态不可取消 |

# 智约 · 校园共享空间预约平台

「智约」是一款面向校园的共享空间预约平台：学生按标准化时段查询、预约、签到共享空间；管理员负责场地维护、预约审批、利用率统计与爽约管理。作业二完成了**从预约到 AI 智能推荐的完整闭环**。

> 作业一 · 项目准备阶段的业务规则与验收口径以《业务规则卡确认单》为准，学期内不得变更。
> 作业二 · 项目编码阶段，交付可运行代码 + 接口文档 + 数据库设计 + AI 使用日志。
> 作业三 · 集成发布阶段，交付双方言数据库、对象存储适配、前后端契约联调、部署文档与上线记录单。

## 一、快速开始

> **在线演示地址（前后端全通）**：https://obliged-hyena-d5g95251bcc2065d5-1559176696.tcloudbaseapp.com/
> （腾讯云 CloudBase 静态托管前端 + 云托管后端，2026-12-13 实测。页面会自动把 `/api/*` 请求转发到云托管域名，
> 登录/预约/签到等交互在线上即可完整体验。演示账号：`20240001` / 密码 `123456`。
> 云托管 API 域名：`https://zhiyue-364687-8-1559176696.sh.run.tcloudbase.com`，数据库为 CloudBase PostgreSQL。
> 本地运行仍走本地 SQLite，详见下方「本地运行」。）

> **微信小程序**：原生小程序体验版已发布（AppID `wx176b17d6401d9739`），通过 `wx.cloud.callContainer` 内网调用后端，
> 工程在同级目录 `zhiyue-miniprogram/`；二维码见 `docs/go-live-checklist.md` 第八节。

```bash
# 1. 克隆
git clone https://github.com/KiyonoRin17/zhiyue.git
cd zhiyue

# 2. 安装依赖（仅 Flask）
python -m pip install -r requirements.txt

# 3. 启动（首次启动自动建库并写入演示数据）
python backend/app.py

# 4. 浏览器打开
# http://127.0.0.1:5000
```

**演示账号**（密码均为 `123456`）：

| 账号 | 角色 | 说明 |
|---|---|---|
| `20240001` | 学生 | 可预约、签到、查看信用分 |
| `T001` | 场地管理员 | 审批 A101 的预约 |
| `ADMIN` | 学院管理员 | 查看全院统计与爽约名单 |

## 二、架构图

```
┌─────────────────────────────────────────────────────────┐
│                    浏览器（Web 前端）                      │
│   frontend/index.html + css/style.css + js/app.js        │
│   学生端：预约/空档/签到/我的预约/AI推荐/信用分              │
│   管理端：审批/统计/爽约名单/场地                          │
└───────────────────────┬─────────────────────────────────┘
                        │ HTTP / JSON (fetch)
┌───────────────────────▼─────────────────────────────────┐
│                  Flask 后端 (backend/app.py)             │
│  ┌──────────┬──────────┬──────────┬──────────┬────────┐  │
│  │ 认证模块  │ 预约模块  │ 签到模块  │ 统计模块  │ AI推荐 │  │
│  └────┬─────┴────┬─────┴────┬─────┴────┬─────┴───┬────┘  │
│       │          │          │          │         │       │
│  ┌────▼──────────▼──────────▼──────────▼─────────▼────┐  │
│  │  业务服务层 services/                                │  │
│  │  slot.py(规则卡判定) booking.py stats.py recommend.py │  │
│  └────────────────────┬───────────────────────────────┘  │
└──────┬───────────────────────────────┬──────────────────┘
       │ db.py 双方言                   │ storage.py 对象存储
┌──────▼──────────────────┐   ┌────────▼──────────────────┐
│ 数据库（可切换）          │   │ 图片存储（可切换）          │
│ 本地: SQLite zhiyue.db   │   │ 本地: data/uploads         │
│ 云端: MySQL 8.0          │   │ 云端: 腾讯云 COS / 阿里云 OSS│
│ 7 张表，上层接口一致       │   │ 二进制不进库，只存 URL      │
└─────────────────────────┘   └───────────────────────────┘

部署形态（作业三）：Nginx 托管前端 + /api 同域反代到 Flask，
systemd 守护后端，HTTPS 由 Let's Encrypt 提供，密钥走环境变量。
```

## 三、目录说明

```
zhiyue/
├── backend/                   # 后端服务
│   ├── app.py                 # Flask 入口：路由、种子数据、自动释放、上传接口
│   ├── config.py              # 全局配置、规则卡参数、错误码、环境变量
│   ├── db.py                  # SQLite / MySQL 双方言连接、schema、事务  ← 作业三
│   ├── storage.py             # 对象存储适配（local / COS / OSS）  ← 作业三
│   └── services/              # 业务服务层
│       ├── slot.py            # 时段校验与 15 分钟间隔冲突判定
│       ├── booking.py         # 预约/查询/签到/取消/自动释放/爽约
│       ├── stats.py           # 利用率、爽约名单、待审批
│       └── recommend.py       # AI 智能推荐打分算法
├── deploy/                    # 部署配置模板  ← 作业三
│   ├── nginx.conf             # 静态托管 + /api 反代 + 子路由回退
│   └── zhiyue.service         # systemd 进程守护
├── frontend/                  # Web 前端（原生 HTML/CSS/JS）
│   ├── index.html
│   ├── css/style.css
│   └── js/app.js
├── docs/                      # 交付文档
│   ├── 业务规则卡确认单-已填写.docx   # 作业一
│   ├── 需求说明书.docx                 # 作业一
│   ├── 小组分工与贡献表.docx           # 作业一
│   ├── 低保真原型.pdf                  # 作业一
│   ├── api.md                          # 作业二：接口文档
│   ├── database.md                     # 作业二：数据库设计说明
│   ├── ai-log.md                       # 作业二：AI 使用日志（≥15 条）
│   ├── deployment.md                   # 作业三：部署文档  ← 作业三
│   └── go-live-checklist.md            # 作业三：上线记录单  ← 作业三
├── scripts/                   # 运维脚本
│   ├── test_api.py            # 作业二：端到端验收测试（24 项）
│   ├── test_contract.py       # 作业三：前后端契约联调（22 项）  ← 作业三
│   └── seed_demo.py           # 作业三：初始化数据（≥3 场地/≥5 时段/≥10 预约）  ← 作业三
├── tests/                     # 测试
├── data/                      # 运行时生成（已 gitignore）：SQLite 数据库与上传文件
├── requirements.txt
└── README.md
```

## 四、环境变量清单

| 变量 | 默认值 | 说明 |
|---|---|---|
| `ZHIYUE_DB_TYPE` | `sqlite` | `sqlite` 本地 / `mysql` 云端（作业三） |
| `ZHIYUE_DB` | `data/zhiyue.db` | SQLite 文件路径 |
| `ZHIYUE_SECRET` | `zhiyue-dev-secret-change-me` | Flask 密钥，生产环境务必修改 |
| `ZHIYUE_DEBUG` | `0` | 设为 `1` 开启 Flask 调试模式 |
| `ZHIYUE_STORAGE` | `local` | 对象存储：`local` / `cos` / `oss`（作业三） |

云端 MySQL 与对象存储的完整变量清单（含密钥占位符写法）见 **`docs/deployment.md` 第 5 节**。

**密钥配置**：复制 `.env.example` 为 `.env`，填入真实值即可，启动时自动加载（零依赖解析器）。
`.env` 已在 `.gitignore` 中排除，绝不入库。对象存储的作业三验收状态见
`docs/go-live-checklist.md` 第六节（阿里云 OSS 已实测：上传返回可访问 URL、二进制不入库）。

示例：

```bash
# Windows CMD（注意是反斜杠）
set ZHIYUE_DB=D:\data\zhiyue.db
python backend/app.py

# 云端 MySQL
set ZHIYUE_DB_TYPE=mysql
set ZHIYUE_MYSQL_HOST=127.0.0.1
set ZHIYUE_MYSQL_PASSWORD=<你的密码>
python backend/app.py
```

## 五、业务规则参数（作业一锁定）

| 参数 | 取值 | 实现位置 |
|---|---|---|
| 最小预约粒度 | 30 分钟 | `config.SLOT_MINUTES`，`slot.validate_slot` |
| 单次最长时长 | 3 小时 | `config.MAX_DURATION_MINUTES` |
| 相邻时段间隔 | 15 分钟 | `config.BUFFER_MINUTES`，`slot.has_conflict` |
| 提前预约窗口 | 7 天 | `config.BOOKING_WINDOW_DAYS` |
| 未签到自动释放 | 15 分钟 | `config.AUTO_RELEASE_MINUTES`，`booking.auto_release` |
| 爽约停权 | 3 次停 7 天 | `config.NO_SHOW_LIMIT/BAN_DAYS`，`booking._apply_no_show` |

## 六、常见错误排查

| 现象 | 原因 | 解决 |
|---|---|---|
| `ModuleNotFoundError: No module named flask` | 未安装依赖 | `python -m pip install -r requirements.txt` |
| 打开页面 404 | 没从项目根目录启动 | 必须在 `zhiyue/` 下执行 `python backend/app.py` |
| 端口 5000 被占用 | 其他程序占用 | 改 `app.py` 末行 `port=5001` |
| 登录失败 | 账号或密码错误 | 用演示账号 `20240001 / 123456` |
| 预约提示「时段冲突」 | 与已有预约间隔不足 15 分钟 | 换时段；规则卡要求 10:00-11:00 与 11:00-12:00 视为冲突 |
| 签到提示「超时」 | 超过开始后 15 分钟 | 演示时选未来时段或用管理员手动签到 |
| 数据库锁定 `database is locked` | 多进程同时写 | 单进程运行；SQLite 已设 10s 超时 |
| 想重置演示数据 | 数据库已有内容 | 删除 `data/zhiyue.db` 后重启，自动重建种子数据 |

## 七、验收测试

```bash
python scripts/test_api.py        # 功能验收：24 项（作业二）
python scripts/test_contract.py   # 前后端契约联调：22 项（作业三）
```

- `test_api.py`：健康检查、登录、空档查询、预约下单、冲突判定、签到、取消、AI 推荐、统计、6 项规则卡边界用例。
- `test_contract.py`：模拟前端 `API.get/post` 的字段消费方式，逐接口验证 `{code,message,data}` 契约，消除"本地能跑、联调就崩"的字段错配。

部署到云端、需要符合作业三初始化数据要求（≥3 场地/≥5 时段/≥10 历史预约）时：

```bash
python scripts/seed_demo.py       # 覆盖写入演示数据，页面不空
```

## 八、Git 仓库与分支策略

- 远程仓库：`https://github.com/KiyonoRin17/zhiyue`（公开，供老师克隆）
- 主干 `main` + 功能分支 `feat/*`
- 提交前缀：`feat: / fix: / docs: / refactor:`

分组：软工B班 · 第 7 组　组长：周桥（本组 1 人，全部任务独立完成）

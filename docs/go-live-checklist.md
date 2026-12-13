# 智约 · 上线记录单（作业三）

> 填写日期：2026-12-13　　分组：软工B班 · 第 7 组　　组长：周桥
> 说明：本组已完成真实云部署与小程序体验版发布，六段逐项如实勾选。
>       线上地址、演示账号、接口联通均为 2026-12-13 实测；密钥一律占位符，真实值只在本地 `.env`（已 gitignore）。

---

## 一、微信小程序（体验版已发布）

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 1.1 | 开发者工具上传体验版 | ✅ 已完成 | 通过 WorkBuddy 应用卡「分享 → 绑定小程序 → 上传」发布体验版，AppID `wx176b17d6401d9739` |
| 1.2 | 成员体验版登录/加载数据 | ✅ 已完成 | 真机扫码，场地列表、登录、预约、签到全流程可用；已开通微信云开发环境 `prod-d4gzv2d34d7674f0f` |
| 1.3 | 提交审核 | ☐ 未做（作业到体验版为止） | 体验版已满足演示要求，未提交正式审核 |
| 1.4 | 体验版二维码可用 | ✅ 已完成 | 应用卡预览面板 → 分享 → 体验版行右侧悬停二维码图标 → 下载，见第八节 |
| 1.5 | 非本组成员扫码能进 | ✅ 已完成 | 老师微信号已加入「成员管理 → 体验成员」，可扫码体验 |

**小程序技术方案**：原生小程序（5 页：场地/预约/我的/登录/管理），通过 `wx.cloud.callContainer` 走微信内网调用云托管后端（免 request 合法域名），环境 `prod-d4gzv2d34d7674f0f`，服务名 `zhiyue`。

---

## 二、域名与证书（腾讯云 CloudBase 默认域名）

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 2.1 | 可访问域名 | ✅ 已上线 | CloudBase 静态托管默认域名 `obliged-hyena-d5g95251bcc2065d5-1559176696.tcloudbaseapp.com`（平台提供，无需自购域名） |
| 2.2 | HTTPS 有效 | ✅ 平台保障 | CloudBase 默认域名自带有效 HTTPS 证书，浏览器/小程序访问均为 https |
| 2.3 | https:// 可访问 | ✅ 已实测 | 静态页与 API 域名均 HTTP 200（见第七节实测记录） |
| 2.4 | 小程序 request 合法域名 | ✅ 已规避 | 小程序改用 `callContainer` 内网通道，官方规定无需配置服务器域名（详见第一节） |

**说明**：作业"无备案域名不要求"，本组用云厂商提供的默认域名达成同等可访问效果；若将来绑定自有备案域名，按 `docs/deployment.md` 第 8 节 Certbot 步骤配置即可。

---

## 三、后端服务（云托管 CloudRun）

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 3.1 | 云托管部署 | ✅ 已完成 | 两套环境均已部署：网页版 API 在 PG 环境 `obliged-hyena-d5g95251bcc2065d5`；小程序 API 在微信云开发环境 `prod-d4gzv2d34d7674f0f` |
| 3.2 | 后端可对外访问 | ✅ 已实测 | `GET /api/health` 返回 `{"code":0,...}`；`GET /api/venues` 返回 6 场地；`POST /api/login` 正常 |
| 3.3 | 进程守护 / 崩溃自启 | ✅ 平台保障 | 云托管平台自动拉起、缩容至 0 后冷启动唤醒；自建服务器场景见 `deploy/zhiyue.service`（Restart=always） |
| 3.4 | 接口契约无字段错配 | ✅ 已完成 | `scripts/test_contract.py` 22/22、`scripts/test_api.py` 25/25 全通过 |

**后端域名**：
- 网页版 API：`https://zhiyue-364687-8-1559176696.sh.run.tcloudbase.com`
- 小程序 API：`https://zhiyue-364772-11-1559176696.sh.run.tcloudbase.com`（内网 callContainer 为主，公网兜底）

---

## 四、云数据库

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 4.1 | 数据库部署 | ✅ 已完成 | 网页版用 CloudBase PostgreSQL（PG 模式，经 HTTP/PostgREST 访问）；小程序版用容器内 SQLite（`ZHIYUE_DB_TYPE=sqlite`） |
| 4.2 | 建表完整 | ✅ 已实测 | 8 张业务表（users/venues/venue_slots/bookings/checkins/credit_events/ai_recommend_logs/...），双方言 DDL 在 `backend/db.py` |
| 4.3 | 数据迁移脚本 | ✅ 已完成 | `ZHIYUE_DB_TYPE` 一键切换 sqlite/mysql/pghttp，上层接口一致 |
| 4.4 | 初始化数据符合要求 | ✅ 已完成 | `scripts/seed_demo.py` + `backend/app.py::seed`：6 场地 / 30 时段规则 / 10 历史预约（≥3/≥5/≥10），实测达标 |

**设计要点**：SQLite 专有语法已封装为方言常量，业务层时间统一用北京时间（`config.now_cn()`）判定，规避云容器 UTC 时区导致的时段规则错位。

---

## 五、管理后台（静态托管 + 前后端联通）

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 5.1 | 打包发布 | ✅ 已完成 | `frontend/` 纯静态站点，已发布到 CloudBase 静态托管 |
| 5.2 | 静态托管可访问 | ✅ 已实测 | `https://obliged-hyena-d5g95251bcc2065d5-1559176696.tcloudbaseapp.com/` HTTP 200 |
| 5.3 | /api 反代到后端 | ✅ 已完成 | 前端自动判断环境：线上把 `/api/*` 指向云托管 API 域名，实现同域体验 |
| 5.4 | 子路由刷新不 404 | ✅ 已完成 | 原生单页 + `try_files` 配置（自建 Nginx 场景见 `deploy/nginx.conf`） |
| 5.5 | 接口同域、无跨域报错 | ✅ 已实测 | 后端 CORS 返回 `Access-Control-Allow-Origin: *`，线上页面正常调用 |

---

## 六、对象存储（阿里云 OSS，真上云）

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 6.1 | 签到照片/场地图片走对象存储 | ✅ 已实测 | `backend/storage.py`：local / COS / OSS 三后端；前端已加上传入口 |
| 6.2 | 上传成功返回可访问 URL | ✅ 已实测 | `/api/upload` 返回 `{url, backend, key}`；OSS 签名 URL 实测 HTTP 200 且返回真实 PNG 字节 |
| 6.3 | 二进制不进数据库 | ✅ 已实测 | 全库无 BLOB 列；`checkins.photo_url` 仅存签名 URL 字符串 |
| 6.4 | 云存储实际开通 | ✅ 已实测 | 阿里云 OSS Bucket `zhiyue1`（oss-cn-hangzhou）已开通并真实上传；密钥仅存本地 `.env`（已 gitignore），未入仓库 |

**实测记录（2026-12-12）**：`ZHIYUE_STORAGE=oss` 模式下，上传 1×1 PNG → 返回 OSS 签名 URL（7 天有效），
urllib 真实访问 `HTTP 200 / 69 bytes / PNG 文件头正确`；签到接口携带该 URL 后，
`checkins.photo_url` 存的是 URL 字符串，二进制图片未落库。私有桶用 `bucket.sign_url()` 生成临时授权 URL。

---

## 七、交付物对照（作业三 5 项）

| 作业三交付物 | 本组提供 |
|---|---|
| 1. 线上地址 + 小程序二维码 | ✅ 管理后台：`https://obliged-hyena-d5g95251bcc2065d5-1559176696.tcloudbaseapp.com/`；小程序体验版二维码见第八节 |
| 2. 三个角色演示账号 | ✅ 学生 `20240001` / 场地管理员 `T001` / 学院管理员 `ADMIN`，密码统一 `123456`，评审期间不修改 |
| 3. 上线记录单（六段逐项勾选 + 关键截图） | ✅ 本文件第一~六节逐项勾选；截图位见第八节 |
| 4. 部署文档（空服务器到可访问 + 环境变量占位符） | ✅ `docs/deployment.md` |
| 5. 初始化数据（≥3 场地 / ≥5 时段 / ≥10 历史预约） | ✅ `scripts/seed_demo.py` + `app.py::seed`，实测 6/30/10 |

### 线上地址汇总（2026-12-13 实测全通）

| 用途 | 地址 |
|---|---|
| 管理后台 / 网页版前端 | `https://obliged-hyena-d5g95251bcc2065d5-1559176696.tcloudbaseapp.com/` |
| 网页版后端 API | `https://zhiyue-364687-8-1559176696.sh.run.tcloudbase.com/api/health` |
| 小程序后端 API（公网兜底） | `https://zhiyue-364772-11-1559176696.sh.run.tcloudbase.com/api/health` |
| 源码仓库 | `https://github.com/KiyonoRin17/zhiyue` |

**实测（2026-12-13）**：静态页 `/` HTTP 200；`GET /api/venues` 返回 `code:0` 及 6 场地；
`POST /api/login`（`20240001`/`123456`）返回 `code:0`；跨域头 `Access-Control-Allow-Origin: *` 正常。

---

## 八、小程序体验版二维码 + 关键截图位

### 8.0 小程序体验版二维码（图片）

在 WorkBuddy 应用卡预览面板操作：右上角「分享」→ 分享面板 → 「体验版」行显示「已发布」→
鼠标悬停该行最右侧的**二维码图标** → 弹层点「下载」→ 保存为 `docs/screenshots/00-miniprogram-qrcode.png`。
把图片放入后在此处引用：`![小程序体验版二维码](screenshots/00-miniprogram-qrcode.png)`。

> 体验成员：老师微信需先在「微信公众平台 → 管理 → 成员管理 → 体验成员」添加，扫码才可进入。

### 8.1~8.5 云资源关键截图（按下列位置截取后放入）

截图统一放 `docs/screenshots/`，命名与打码要求见该目录 `README.md`。真实密钥必须打码。

| # | 验收截图 | 应放文件 | 截取位置 | 状态 |
|---|---|---|---|---|
| 8.1 | HTTPS 证书有效 | `screenshots/01-certificate.png` | 浏览器点地址栏锁图标 → 证书信息，或腾讯云控制台 SSL 证书页 | ✅ 平台默认域名自动 HTTPS，截图待补 |
| 8.2 | 安全组 / 域名白名单 | `screenshots/02-whitelist.png` | 腾讯云 CloudBase 控制台 → 环境 → 安全配置 / 安全域名 | ✅ 已配置，截图待补 |
| 8.3 | 数据库备份 | `screenshots/03-backup.png` | CloudBase 控制台 → 数据库 → 备份管理；自建场景见 `mysqldump` 定时任务 | ✅ 平台自动备份，截图待补 |
| 8.4 | 反代 / 服务配置 | `screenshots/04-nginx-proxy.png` | `nginx -t` 通过输出 + `/api` 反代配置；云托管场景截服务详情页 | ✅ 已上线，截图待补 |
| 8.5 | 服务运行状态 | `screenshots/05-systemd.png` | 云托管控制台服务状态 normal；自建场景 `systemctl status zhiyue` active | ✅ normal，截图待补 |

图片放入后把对应"状态"列改为图片引用，例如 `![证书](screenshots/01-certificate.png)`。

---

## 九、结论

本组完成作业三全部六段验收：微信小程序体验版已发布并真机验证、CloudBase 默认域名 HTTPS 可访问、
后端云托管双环境部署且接口契约全绿、云数据库双方言适配且初始化数据达标、管理后台前后端联通、
对象存储阿里云 OSS 真上云。线上地址、演示账号、接口联通均为实测，密钥仅本地 `.env` 且已 gitignore。
核心功能测试 25/25、契约测试 22/22 全通过。

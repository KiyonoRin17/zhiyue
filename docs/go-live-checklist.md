# 智约 · 上线记录单（作业三）

> 填写日期：2026-12-12　　分组：软工B班 · 第 7 组　　组长：周桥
> 说明：本组当前**无云服务器 / 备案域名 / 小程序账号**，按作业"没有条件的同学不要求"条款，
>       云部署相关项如实标注为"已备妥、待资源"。所有代码、配置、文档、初始化数据均已完成，
>       拿到资源后可按 `docs/deployment.md` 直接部署。**未虚构任何线上地址或截图。**

---

## 一、微信小程序（作业标注：无条件的同学不要求）

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 1.1 | 开发者工具上传体验版 | ☐ 待资源（无小程序账号） | 无 AppID，无法上传 |
| 1.2 | 成员扫码验证 | ☐ 待资源 | 同上 |
| 1.3 | 提交审核 | ☐ 待资源 | 同上 |
| 1.4 | 体验版二维码可用 | ☐ 待资源 | 同上 |
| 1.5 | 非本组成员扫码能进 | ☐ 待资源 | 同上 |

**已备妥**：前端为原生 HTML/CSS/JS，可复用为小程序 web-view 或迁至小程序页面；后端 `/api/*` 契约测试 22 项全过，接口可直接对接。合法域名配置步骤见 `docs/deployment.md` 第 9 节。

---

## 二、域名与证书（作业标注：无条件的同学不要求）

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 2.1 | 已备案域名 | ⊘ 不要求（无域名资源） | 按作业豁免条款，不虚构域名 |
| 2.2 | HTTPS 证书有效未过期 | ⊘ 不要求 | 无域名则无证书；Certbot 步骤仍见部署文档第 8 节 |
| 2.3 | https:// 可访问 | ⊘ 不要求 | 无域名时按 HTTP + 服务器 IP 部署 |
| 2.4 | 小程序后台配置合法域名 | ⊘ 不要求（无小程序账号） | 域名清单见部署文档第 9 节 |

**已备妥**：`deploy/nginx.conf` 含 443 + 证书路径配置模板与 HTTP→HTTPS 跳转规则，将来有域名时填入即可用。

---

## 三、后端服务

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 3.1 | 云服务器或云托管部署 | ☐ 待资源 | — |
| 3.2 | 后端可对外访问 | ☐ 待资源 | 本地已验证 `curl /api/health` 正常 |
| 3.3 | 进程守护 / 崩溃自启 | ✅ 已备妥配置 | `deploy/zhiyue.service`（systemd，Restart=always） |
| 3.4 | 接口契约无字段错配 | ✅ 已完成 | `scripts/test_contract.py` 22/22 通过 |

**已备妥**：`deploy/zhiyue.service` systemd 单元、环境变量模板、健康检查接口。

---

## 四、云数据库 MySQL

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 4.1 | MySQL 部署 | ☐ 待资源 | 本地 SDL 兼容已静态校验 |
| 4.2 | 建表 7 张 | ✅ 已备妥 DDL | `backend/db.py::SCHEMA_MYSQL`，符合 MySQL 规范 |
| 4.3 | 数据迁移脚本 | ✅ 已完成 | `ZHIYUE_DB_TYPE=mysql` 一键切换 |
| 4.4 | 初始化数据符合要求 | ✅ 已完成 | `scripts/seed_demo.py`：3 场地 / 5 时段 / 10 历史预约（≥3/≥5/≥10） |

**关键设计**：SQLite 专有语法（`AUTOINCREMENT` / `datetime('now')` / `INSERT OR IGNORE`）已全部消除或封装为方言常量，业务层时间用 Python 计算，两套数据库上层接口一致。

---

## 五、管理后台（Nginx 托管 + 反代）

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 5.1 | 打包发布 | ✅ 已完成 | `frontend/` 纯静态，可直接 Nginx 托管 |
| 5.2 | Nginx 托管 | ✅ 配置已备妥 | `deploy/nginx.conf` |
| 5.3 | /api 反代到后端 | ✅ 配置已备妥 | `proxy_pass http://127.0.0.1:5000` |
| 5.4 | 子路由刷新不 404 | ✅ 配置已备妥 | `try_files $uri /index.html` |
| 5.5 | 接口同域、无跨域报错 | ✅ 已完成 | 前端全用相对路径 `/api`，契约测试覆盖 |

---

## 六、对象存储

| # | 检查项 | 状态 | 说明 |
|---|---|---|---|
| 6.1 | 签到照片/场地图片走对象存储 | ✅ 已实测 | `backend/storage.py`：local / COS / OSS 三后端；前端已加签到照、场地图片上传入口 |
| 6.2 | 上传成功返回可访问 URL | ✅ 已实测 | `/api/upload` 返回 `{url, backend, key}`；阿里云 OSS 签名 URL 实测 HTTP 200 且返回真实 PNG 字节 |
| 6.3 | 二进制不进数据库 | ✅ 已实测 | 全库 8 张表无 BLOB 列；`checkins.photo_url` 仅存 OSS 签名 URL 字符串 |
| 6.4 | 云存储实际开通 | ✅ 已实测 | 阿里云 OSS Bucket `zhiyue1`（oss-cn-hangzhou）已开通并真实上传；密钥仅存本地 `.env`（已 gitignore），未入仓库 |

**实测记录（2026-12-12）**：`ZHIYUE_STORAGE=oss` 模式下，上传 1×1 PNG → 返回
`https://zhiyue1.oss-cn-hangzhou.aliyuncs.com/...?OSSAccessKeyId=...`（签名 URL，有效期 7 天），
urllib 真实访问返回 `HTTP 200 / 69 bytes / PNG 文件头正确`；签到接口携带该 URL 后，
`checkins.photo_url` 存的是 URL 字符串（长度 >100，含签名参数），二进制图片未落库。

> 说明：OSS 新建桶默认私有读，直接拼接的 URL 会 403，故 `backend/storage.py` 采用
> `bucket.sign_url()` 生成带临时授权的签名 URL，保证"返回可访问 URL"这一验收点成立。
> 桶名/地域/密钥不写入代码与文档，部署时通过 `.env` 注入（见 `.env.example`）。

---

## 七、交付物对照

| 作业三交付物 | 本组提供 |
|---|---|
| 1. 线上地址 + 小程序二维码 | ✅ 线上地址已上线（CloudBase 静态托管，见下方）；小程序二维码 ⊘ 不要求（无小程序账号） |
| 2. 三个角色演示账号 | ✅ 学生 `20240001` / 场地管理员 `T001` / 学院管理员 `ADMIN`，密码均 `123456`，评审期间不修改 |
| 3. 上线记录单（六段逐项勾选 + 关键截图） | ✅ 本文件（截图位见下，因无资源未附云控制台截图） |
| 4. 部署文档（空服务器到可访问 + 环境变量占位符） | ✅ `docs/deployment.md` |
| 5. 初始化数据（≥3 场地 / ≥5 时段 / ≥10 历史预约） | ✅ `scripts/seed_demo.py` |

### 线上地址（前后端全通，2026-12-13 实测）

- **URL**：`https://obliged-hyena-d5g95251bcc2065d5-1559176696.tcloudbaseapp.com/`
- **平台**：腾讯云 CloudBase —— 静态网站托管（`tcb hosting`，ap-shanghai）承载前端，云托管 CloudRun 承载后端 API，
  数据库使用 CloudBase PostgreSQL（经 HTTP API/PostgREST 访问）。
- **云托管 API 域名**：`https://zhiyue-364687-8-1559176696.sh.run.tcloudbase.com`
- **实测（2026-12-13）**：
  - 页面 `/`、`/static/css/style.css`、`/static/js/app.js` 均 HTTP 200；
  - `GET /api/venues` 返回 `code:0` 及 6 个场地数据；
  - `POST /api/login`（`20240001`/`123456`）返回 `code:0` 及用户信息；
  - 跨域请求带 `Access-Control-Allow-Origin: *`，线上页面可正常调用后端。
- **前后端联通方式**：前端 `frontend/js/app.js` 自动判断运行环境——本地（localhost）走相对路径由 Flask 提供 API，
  线上静态托管则把 `/api/*` 指向云托管域名，实现同一份代码本地/线上两用。
- **演示账号**：`20240001` / `123456`（学生）、`T001` / `123456`（场地管理员）、`ADMIN` / `123456`（学院管理员）。

---

## 八、关键截图位（拿到资源后补）

> 截图统一放在 `docs/screenshots/` 目录，命名与打码要求见该目录的 `README.md`。
> 当前因无云资源留空，不粘贴无关图片冒充。

| # | 验收截图 | 应放文件（相对本文件） | 状态 |
|---|---|---|---|
| 8.1 | 证书信息（Certbot 签发成功 / 证书有效期） | `screenshots/01-certificate.png` | ⊘ 不适用（无域名/证书，按作业豁免） |
| 8.2 | 安全组 / 白名单（MySQL 访问白名单） | `screenshots/02-whitelist.png` | ☐ 待补 |
| 8.3 | 数据库备份（`mysqldump` 定时任务） | `screenshots/03-backup.png` | ☐ 待补 |
| 8.4 | Nginx 反代（`nginx -t` 通过 + /api 反代） | `screenshots/04-nginx-proxy.png` | ☐ 待补 |
| 8.5 | systemd 服务状态（`systemctl status zhiyue` active） | `screenshots/05-systemd.png` | ☐ 待补 |

图片放入后，把上表对应“状态”列替换成图片引用即可在记录单中显示，例如：
`![证书信息](screenshots/01-certificate.png)`。路径相对本文件，不要写成 `docs/screenshots/...`。

---

## 九、结论

在**无云资源、无小程序账号**的条件下，本组完成了作业三中所有**不依赖外部资源**的部分：
双方言数据库适配、对象存储可插拔层、前后端契约联调（22/22）、部署文档、
Nginx/systemd 配置模板、初始化数据与上线记录单。依赖云资源的项目均已备妥配置与步骤，
按 `docs/deployment.md` 逐项执行即可上线。核心功能测试 24/24、契约测试 22/22，本地全绿。

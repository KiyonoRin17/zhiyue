# CloudBase 云托管部署说明（后端 API）

线上静态页面只负责展示，真正的 `/api` 接口部署在 CloudBase 云托管，数据与数据库使用 CloudBase PostgreSQL（通过 HTTP API 访问）。

## 一、准备

1. 开通云托管（体验版不支持，需按量计费或购买资源套餐）。
2. 在 CloudBase 控制台 → 环境 → 数据库，确认 PostgreSQL 已开通，并拿到 API Key。
3. 确认 GitHub 仓库 `KiyonoRin17/zhiyue` 的 `main` 分支已包含根目录的 `Dockerfile`、`server.py`、`requirements.txt`、`backend/`（含 `pghttp.py`）。

## 二、新建服务表单怎么填

| 表单项 | 填什么 |
| --- | --- |
| 服务名称 | `zhiyue-api` |
| 部署方式 | 代码仓库 / 从 GitHub 拉取 |
| 代码仓库 | `KiyonoRin17/zhiyue` |
| 分支 | `main` |
| 代码目录 | `/`（仓库根目录） |
| 构建方式 | Dockerfile（使用根目录的 `Dockerfile`） |
| 容器端口 / 服务端口 | `80` |
| 实例规格 | 默认最小规格即可 |
| 实例数量 | 最小 0 / 最大 1（作业演示足够） |

## 三、环境变量（重要）

在「环境变量」处逐条添加，**不要把真实密钥写进仓库文件**：

| 变量名 | 值 |
| --- | --- |
| `ZHIYUE_DB_TYPE` | `pghttp` |
| `CLOUDBASE_ENV_ID` | `obliged-hyena-d5g95251bcc2065d5` |
| `CLOUDBASE_API_KEY` | 你在控制台复制的 API Key（仅填在表单，不进代码） |
| `PORT` | 可不填，云托管会自动注入；Dockerfile 已默认 80 |

## 四、构建后验证

部署成功后，用云托管分配的外网域名访问：

- `GET https://<你的服务域名>/api/venues` 应返回 `{ "code": 0, ... }`
- 若返回 5xx，到「日志」里查看启动日志（常见原因：API Key 填错、PG 表未初始化）。

数据库表结构初始化脚本：`scripts/pg_setup.py`（在已配置好环境变量的本地或云开发环境中执行）。

## 五、与线上静态页面联通

静态页面地址：`https://obliged-hyena-d5g95251bcc2065d5-1559176696.tcloudbaseapp.com/`

把前端 `frontend/js/app.js` 中的 API 基址改为云托管服务域名（形如 `https://<服务域名>`），重新部署静态托管即可实现线上页面调用线上 API。

# 智约 · 部署文档（作业三）

> 目标：**从一台空白 Linux 服务器到浏览器可访问**的完整步骤。密钥一律用占位符 `<...>`，仓库中不得出现真实密钥。
> 适用：腾讯云 / 阿里云 Ubuntu 22.04 云服务器，域名已备案并解析到该服务器。

---

## 0. 部署架构

```
   用户浏览器 / 小程序
          │ HTTPS
   ┌──────▼──────┐
   │   Nginx 80/443   ← 静态前端 + /api 反代 + 上传文件托管
   └──────┬──────┘
          │ 127.0.0.1:5000（同域，无跨域）
   ┌──────▼──────┐        ┌──────────────┐
   │ Flask 后端   │───────►│ MySQL 8.0    │ （云数据库或本机）
   │ systemd 守护 │        │ 对象存储 COS/OSS（图片）
   └─────────────┘        └──────────────┘
```

三个要点（对应作业三技术分）：
1. **同域**：`/api` 由 Nginx 反代到 Flask，前后端同域，零 CORS 报错。
2. **子路由不 404**：`try_files $uri /index.html` 回退。
3. **二进制不进库**：图片走对象存储，数据库只存 URL。

---

## 1. 准备服务器与域名

```bash
# 1.1 购买云服务器（2核2G 起），系统选 Ubuntu 22.04
# 1.2 安全组放行：22(SSH)、80(HTTP)、443(HTTPS)、3306(仅内网/本机需要)
# 1.3 域名备案通过，A 记录解析到服务器公网 IP

# 1.4 登录服务器后更新系统
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-pip python3-venv nginx git curl
```

---

## 2. 安装 MySQL 并建库

```bash
sudo apt install -y mysql-server
sudo systemctl enable --now mysql

# 安全初始化（设置 root 密码等）
sudo mysql_secure_installation

# 登录 MySQL
sudo mysql -u root -p
```

在 MySQL 里执行（密码用你自己的，**不要提交到仓库**）：

```sql
CREATE DATABASE zhiyue DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'zhiyue'@'127.0.0.1' IDENTIFIED BY '<MYSQL_PASSWORD>';
GRANT ALL PRIVILEGES ON zhiyue.* TO 'zhiyue'@'127.0.0.1';
FLUSH PRIVILEGES;
EXIT;
```

> 如果用云厂商的托管 MySQL，跳过安装，直接在控制台建库建账号，把连接信息填到第 5 步的环境变量。

---

## 3. 拉取代码与安装依赖

```bash
sudo mkdir -p /var/www
cd /var/www
sudo git clone https://github.com/KiyonoRin17/zhiyue.git
cd zhiyue

# 用虚拟环境隔离依赖
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r requirements.txt
sudo .venv/bin/pip install pymysql            # MySQL 驱动
# 对象存储按需装其一：
sudo .venv/bin/pip install cos-python-sdk-v5  # 腾讯云 COS
# sudo .venv/bin/pip install oss2              # 阿里云 OSS
```

`requirements.txt` 在云端需要补充 `pymysql`（本地 SQLite 模式不需要）。

---

## 4. 建表与初始化数据

```bash
cd /var/www/zhiyue
export ZHIYUE_DB_TYPE=mysql
export ZHIYUE_MYSQL_HOST=127.0.0.1
export ZHIYUE_MYSQL_PORT=3306
export ZHIYUE_MYSQL_USER=zhiyue
export ZHIYUE_MYSQL_PASSWORD='<MYSQL_PASSWORD>'
export ZHIYUE_MYSQL_DB=zhiyue

# 建表（7 张表，幂等）
sudo -E .venv/bin/python -c "from backend.db import init_db; print(init_db())"

# 写入符合作业三要求的初始化数据（<3 场地 / <5 时段规则 / <10 历史预约）
sudo -E .venv/bin/python scripts/seed_demo.py
```

> 建表 DDL 见 `backend/db.py` 的 `SCHEMA_MYSQL`，字段类型已按 MySQL 规范调整（短文本用 VARCHAR、时间戳用 TIMESTAMP、建表顺序满足外键依赖）。

---

## 5. 环境变量清单

**本地 SQLite 模式（默认值，无需配置）**：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `ZHIYUE_DB_TYPE` | `sqlite` | `sqlite` 本地 / `mysql` 云端 |
| `ZHIYUE_DB` | `data/zhiyue.db` | SQLite 文件路径 |
| `ZHIYUE_SECRET` | `zhiyue-dev-secret-change-me` | Flask 密钥，**生产必改** |
| `ZHIYUE_DEBUG` | `0` | 生产保持 0 |

**云端 MySQL 模式（新增）**：

| 变量 | 示例 | 说明 |
|---|---|---|
| `ZHIYUE_DB_TYPE` | `mysql` | 切换到 MySQL |
| `ZHIYUE_MYSQL_HOST` | `127.0.0.1` | 数据库地址 |
| `ZHIYUE_MYSQL_PORT` | `3306` | 端口 |
| `ZHIYUE_MYSQL_USER` | `zhiyue` | 用户名 |
| `ZHIYUE_MYSQL_PASSWORD` | `<MYSQL_PASSWORD>` | **密钥占位符** |
| `ZHIYUE_MYSQL_DB` | `zhiyue` | 库名 |

**对象存储（三选一）**：

| 变量 | 说明 |
|---|---|
| `ZHIYUE_STORAGE` | `local` / `cos` / `oss` |
| `ZHIYUE_STORAGE_DIR` | 本地存储目录，默认 `data/uploads` |
| `ZHIYUE_STORAGE_BASE_URL` | 本地模式下对外访问前缀（配 Nginx 时用） |
| `ZHIYUE_COS_BUCKET` / `ZHIYUE_COS_REGION` / `ZHIYUE_COS_SECRET_ID` / `ZHIYUE_COS_SECRET_KEY` | 腾讯云 COS（密钥占位符） |
| `ZHIYUE_OSS_BUCKET` / `ZHIYUE_OSS_REGION` / `ZHIYUE_OSS_ACCESS_KEY_ID` / `ZHIYUE_OSS_ACCESS_KEY_SECRET` | 阿里云 OSS（密钥占位符） |

**密钥落地方式**（二选一，绝不写进仓库）：
```bash
# 方式 A：systemd EnvironmentFile
sudo tee /etc/zhiyue/env > /dev/null <<'EOF'
ZHIYUE_DB_TYPE=mysql
ZHIYUE_MYSQL_PASSWORD=你的真实密码
ZHIYUE_SECRET=你的真实密钥
ZHIYUE_STORAGE=cos
ZHIYUE_COS_SECRET_ID=你的ID
ZHIYUE_COS_SECRET_KEY=你的Key
EOF
sudo chmod 600 /etc/zhiyue/env

# 方式 B：直接编辑 deploy/zhiyue.service 里的占位符（改完注意别 git commit）
```

---

## 6. 启动后端（systemd 守护）

```bash
sudo cp deploy/zhiyue.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now zhiyue
sudo systemctl status zhiyue

# 自测后端（不走 Nginx）
curl http://127.0.0.1:5000/api/health
# 期望：{"code":0,"data":{"status":"healthy",...},"message":"ok"}
```

> `zhiyue.service` 里 `ExecStart` 默认用 `/usr/bin/python3`，若用虚拟环境请改成 `/var/www/zhiyue/.venv/bin/python`。

---

## 7. 配置 Nginx

```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/zhiyue
sudo ln -s /etc/nginx/sites-available/zhiyue /etc/nginx/sites-enabled/

# 改域名
sudo sed -i 's/YOUR_DOMAIN.com/你的域名/g' /etc/nginx/sites-available/zhiyue

# 检查配置并重载
sudo nginx -t
sudo systemctl reload nginx

# 测试
curl http://你的域名/api/health
```

配置已包含：
- `/api/` → `proxy_pass http://127.0.0.1:5000`（同域反代，无跨域）
- `location /` → `try_files $uri /index.html`（子路由刷新不 404）
- `/static/uploads/` → Nginx 直接托管上传图片

---

## 8. 配置 HTTPS 证书

```bash
# Let's Encrypt 免费证书（需域名已解析生效）
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d 你的域名

# 自动续期检查
sudo certbot renew --dry-run
```

Certbot 会自动改写 Nginx 配置加上 443 与证书路径。按 `deploy/nginx.conf` 底部注释手动配置也可。

---

## 9. 小程序合法域名（有小程序账号时）

微信公众平台 → 开发 → 开发管理 → 开发设置 → 服务器域名：

| 配置项 | 填写 |
|---|---|
| request 合法域名 | `https://你的域名` |
| uploadFile 合法域名 | `https://你的域名` |

> 域名必须已备案、已配 HTTPS 证书，且证书链完整。开发阶段可勾选"不校验合法域名"先用 IP 调试。

---

## 10. 验收清单

```bash
# 1. 健康检查
curl https://你的域名/api/health

# 2. 登录（三角色）
curl -X POST https://你的域名/api/login -H 'Content-Type: application/json' \
  -d '{"student_id":"20240001","password":"123456"}'

# 3. 前后端契约（22 项）
cd /var/www/zhiyue && .venv/bin/python scripts/test_contract.py

# 4. 核心功能（24 项）
.venv/bin/python scripts/test_api.py

# 5. 对象存储
curl -F 'file=@测试图片.png' https://你的域名/api/upload

# 6. 子路由刷新（应返回首页 HTML，不是 404）
curl -I https://你的域名/some/route
```

---

## 11. 常见故障

| 现象 | 原因 | 解决 |
|---|---|---|
| 502 Bad Gateway | Flask 没起 / 端口不对 | `systemctl status zhiyue`，看 `journalctl -u zhiyue -f` |
| 接口 CORS 报错 | 前端直接写了后端 IP:5000 | 前端应走相对路径 `/api`，由 Nginx 反代 |
| 子路由刷新 404 | Nginx 缺 try_files | 按第 7 步配置 `try_files $uri /index.html` |
| 数据库连接失败 | 密钥/白名单错 | 查 `/etc/zhiyue/env`，确认 MySQL 允许该来源 IP |
| 上传失败 | 云 SDK 缺失或密钥空 | 系统自动降级 local，看 `/api/storage/info` 的 `active` |
| HTTPS 不受信 | 证书链不全 | `certbot renew` 或检查 intermediate 证书 |

---

## 12. 回滚与备份

```bash
# 数据库备份（每天凌晨 3 点）
# crontab -e 加：
0 3 * * * mysqldump -uzhiyue -p'<MYSQL_PASSWORD>' zhiyue | gzip > /var/backups/zhiyue_$(date +\%F).sql.gz

# 代码回滚
cd /var/www/zhiyue && git log --oneline -5 && git checkout <commit>
sudo systemctl restart zhiyue
```

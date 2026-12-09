# 智约 · 校园共享空间预约平台

「智约」是一款面向校园的共享空间预约小程序，让学生可以按标准化时段查询、预约、签到共享空间；管理员负责场地维护、预约审批、利用率统计与爽约管理。

> 作业一 · 项目准备阶段。业务规则与验收口径以《业务规则卡确认单》为准，学期内不得变更。

## 工程目标达成情况

| 作业要求 | 状态 | 说明 |
|---|---|---|
| 可克隆 | ✅ | 本仓库为完整 Git 仓库，push 到 GitHub 后按第五节命令 clone |
| 可运行 | ✅ | `python backend/app.py` 可直接运行时段模型演示，零依赖 |
| 有分支约定 | ✅ | 主干 `main` + 功能分支 `feat/*`，命名规范见第四节 |

## 一、业务参数（本组基准，学期内不得更换）

| 参数 | 取值 |
|---|---|
| 最小预约粒度 | 30 分钟 |
| 单次最长时长 | 3 小时 |
| 相邻时段 | 需间隔 15 分钟 |
| 提前预约窗口 | 7 天 |
| 未签到自动释放 | 15 分钟 |
| 爽约停权 | 3 次，停 7 天 |

## 二、目录结构

```
zhiyue/
├── frontend/    # 小程序前端（页面与交互）
├── backend/     # 后端服务（预约、冲突判定、权限、统计）
├── docs/        # 项目文档（规则卡、需求说明书、分工表、低保真原型）
├── scripts/     # 部署与运维脚本
├── run_demo.bat # Windows 双击运行的演示入口
└── README.md    # 本文件
```

## 三、Git 仓库地址

本地仓库：`zhiyue/`（当前工作区内，主干 `main` 已建首次提交）。

**远程仓库地址待补入**：创建远程仓库（GitHub / Gitee / CODE 等）后，把地址填在下面这行。

```bash
# 初始化本地仓库后关联远程（示例）
git remote add origin <你的仓库地址>
git push -u origin main
```

## 四、分支策略

采用「主干 + 功能分支」模型：

- `main`：主干分支，始终可运行、可演示，只通过合并功能分支更新。
- `feat/*`：功能分支，从 `main` 切出，命名格式为 `feat/<模块>-<简述>`。

命名示例：

```
feat/s1-slot-model        # 时段模型与冲突判定
feat/s2-booking-flow      # 预约下单流程
feat/s3-checkin           # 扫码签到与自动释放
feat/s4-credit            # 信用分与爽约停权
feat/s5-admin             # 后台管理与统计
```

工作约定：

1. 每个功能分支只做一件事，改完发起合并，禁止直接向 `main` 提交。
2. 提交信息使用 `feat: / fix: / docs: / refactor:` 前缀，例如 `feat: 实现30分钟时段冲突判定`。
3. 合并前确保本地构建通过、文档与规则卡参数一致。

## 五、快速开始

时段模型演示**零依赖**，只需 Python 3。

**方式一（最简单，Windows 双击运行）**：进入 `zhiyue/` 目录，双击 `run_demo.bat`。窗口会显示运行结果并停在 `请按任意键继续`，不会一闪而过。脚本会自动查找可用的 Python（系统 Python / WorkBuddy 内置 Python / py 启动器），无需手动配置。

**方式二（命令行，各平台通用）**：

```bash
git clone <你的仓库地址>
cd zhiyue
python backend/app.py          # Windows 常用 python；macOS/Linux 常用 python3
# 若 python 不可用，试 python3 backend/app.py
# 或：bash scripts/run_demo.sh
```

预期输出包含 5 条合法性校验（`OK` / `END_BEFORE_START` / `GRANULARITY_MISMATCH` / `DURATION_EXCEEDED` / `CROSS_DAY_FORBIDDEN`）和 2 条相邻冲突判定（`SLOT_CONFLICT` / `ALLOWED`），与需求说明书的约束条目和验收用例一致。

前端页面的完整实现将在功能分支中按分支策略逐步填充。

## 六、交付物（作业一）

| 交付物 | 文件 |
|---|---|
| 业务规则卡确认单 | `docs/业务规则卡确认单-已填写.docx` |
| 需求说明书 | `docs/需求说明书.docx`（已回填仓库地址与原型链接） |
| 小组分工与贡献表 | `docs/小组分工与贡献表.docx` |
| 低保真原型 | `docs/低保真原型.pdf` |
| README | 本文件 |

分组：软工B班 · 第 7 组　　组长：周桥（本组 1 人，全部任务独立完成）

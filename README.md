# 内部聊天室（MySQL + Redis）

《酒店卡口基于 NoSQL 数据库检索技术项目实践》整周实训 **项目一：用 Redis 开发一个聊天室网站**。

- 权威持久层：MySQL 8.0（InnoDB、utf8mb4）
- 实时缓存与状态层：Redis 5.0+
- Web：Python 3.8+、Flask、Jinja2、原生 JavaScript
- 架构：分层单体 + 旁路缓存（Cache-Aside）+ 热冷分层存储

> 交付前请把 GitHub 仓库名（建议本地目录名也一起改）改成指导书要求的 `班级-完整学号-姓名-chatroom`，例如 `24大数据1班-2024xxxxxx-张三-chatroom`，并填写报告封面。完整推送步骤见 [docs/推送到GitHub操作说明.md](docs/推送到GitHub操作说明.md)。

## 1. 项目简介

50 人以内的内部聊天室。用户输入昵称即可进入；页面显示最近消息与在线人数；同一昵称短时间内不能重复发送相同内容；内存中只保留最近 200 条消息，更早的消息仍可从 MySQL 翻查；Redis 或服务重启后历史消息不丢。

核心取舍：**Redis 负责快，MySQL 负责准和久**。Redis 被清空时可以从 MySQL 重建昵称集合和最近 200 条消息；MySQL 不可用时聊天降级为“只写 Redis”，恢复后由归档线程补写。

## 2. 架构与数据架构

- 架构图：[docs/架构图.png](docs/架构图.png)
- 完整说明（六条数据流向、表与 key 清单、一致性策略、故障处理）：[docs/架构与数据架构说明.md](docs/架构与数据架构说明.md)
- 运行效果截图：[docs/screenshots](docs/screenshots)
- 测试原始结果：[docs/test-results](docs/test-results)

数据架构速览（细节见上述文档）：

| 存储 | 内容 | 作用 |
| --- | --- | --- |
| MySQL（冷区） | `account`、`message`、`audit_log` 三张表 | 权威持久化、昵称唯一性最终裁决、历史消息分页 |
| Redis（热区） | `chat:hot`、`chat:online`、`chat:active`、`chat:token:*`、`chat:flood:*`、`chat:archive:queue`、`chat:nicknames` | 最近 200 条消息、在线状态、会话令牌、限流与待归档队列 |

读路径为 Cache-Aside（先读 Redis，未命中回源 MySQL 且只回填最近 200 条）；写路径为 Write-Behind（先写 Redis 热窗口与归档队列，归档线程每 0.5 秒批量落库）。

目录结构：

```
.
├── README.md
├── .gitignore
├── .env.example
├── requirements.txt
├── run.py                  # 启动入口（同时启动归档、在线清理线程）
├── src/
│   ├── app.py              # 视图层：Flask 路由、Cookie、JSON 接口
│   ├── config.py           # 环境变量与业务参数
│   ├── cache.py            # Redis 客户端与 key 统一登记
│   ├── db.py               # MySQL 连接
│   └── services/
│       ├── realtime.py     # 实时服务层
│       ├── persistence.py  # 持久服务层
│       └── archive.py      # 归档 Worker、在线清理
├── templates/              # login.html、chat.html
├── static/                 # style.css、chat.js
├── sql/
│   ├── schema.sql          # 建库建表（可直接执行）
│   └── create_user.sql     # 最小权限账号（改密码后执行）
├── scripts/
│   ├── init_db.py          # 执行 schema.sql
│   ├── seed_demo.py        # 生成演示数据（会清空数据）
│   ├── concurrency_test.py # 并发登录、限流、会话、在线测试
│   ├── perf_test.py        # 发送时延、归档时延、历史分页测试
│   ├── rebuild_redis.py    # Redis 重建 + 差异对比
│   ├── check_consistency.py# 两库对账
│   └── screenshot_demo.py  # 无头浏览器截图
└── docs/
    ├── architecture.html   # 架构图源文件
    ├── 架构图.png
    ├── 架构与数据架构说明.md
    ├── 实训报告-项目一-Redis聊天室.docx
    ├── Trae过程证据说明.md
    ├── 推送到GitHub操作说明.md
    ├── screenshots/
    └── test-results/
```

## 3. 运行步骤

### 3.1 准备 MySQL 与 Redis

```bash
# 建库建表（root 执行）
mysql -u root -p < sql/schema.sql

# 创建最小权限账号：先把 create_user.sql 里的 CHANGE_ME 换成自己的密码
mysql -u root -p < sql/create_user.sql

# 启动 Redis（示例）
redis-server --daemonize yes
```

### 3.2 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填写 MYSQL_USER / MYSQL_PASSWORD / REDIS_HOST 等
```

`.env` 已被 `.gitignore` 忽略，不会提交到 GitHub。

### 3.3 安装依赖并启动

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

浏览器打开 <http://127.0.0.1:5000>，输入昵称即可聊天。

### 3.4 跑测试与演示脚本

```bash
python scripts/seed_demo.py          # 可选：重置并生成演示数据
python scripts/concurrency_test.py   # 并发登录、限流、会话、在线
python scripts/perf_test.py          # 1000 条消息的性能与归档时延
python scripts/rebuild_redis.py      # 清空 Redis 后重建并对比
python scripts/check_consistency.py  # 两库对账
python scripts/screenshot_demo.py    # 生成 docs/screenshots 下的截图
```

测试结果会写入 `docs/test-results/*.json`，报告中的数字均来自这些实际输出。

### 3.5 健康检查

```bash
curl http://127.0.0.1:5000/healthz
# {"ok":true,"version":"1.2.0","redis":true,"mysql":true}
```

Redis 或 MySQL 任一不可用时返回 503，可用于部署探活。

单元测试（不依赖真实 MySQL/Redis 连接）：

```bash
python -m unittest discover -s tests -v
```

## 4. Trae 使用说明

1. **打开工程**：在 Trae 中打开本目录，用内置终端创建虚拟环境并安装依赖。
2. **编码**：所有源文件在 Trae 编辑器中完成；使用 AI 对话分析报错、生成注释和 Commit Message 后自行修订，保证每一行代码都能在答辩时讲清楚。
3. **运行调试**：在 Trae 内置终端启动 MySQL、Redis 和 `python run.py`；把报错贴给 AI 分析的过程截图留痕。
4. **版本管理**：用 Trae 的源代码管理面板暂存、提交、推送。本仓库实际提交历史（`git log --oneline`）为 12 次，全部使用 `feat:` / `refactor:` / `docs:` 前缀：
   - `feat: 搭建项目结构、配置与 Redis/MySQL 客户端`
   - `feat: 实现 Flask 视图层与登录页面`
   - `feat: 实现热消息窗口、刷屏限流与会话令牌`
   - `feat: 实现消息归档、历史分页与建库建表脚本`
   - `feat: 添加数据库初始化、Redis 重建与对账脚本`
   - `feat: 添加并发、性能、演示数据与截图脚本`
   - `docs: 补充架构说明、运行截图与测试结果`
   - `refactor: 并发登录测试扩展为 10 轮并更新结果与截图`
   - `docs: 添加六部分实训报告（含真实测试数据与截图）`
   - `docs: 补充 GitHub 交付与推送操作说明`
   - `feat: v1.1 增强安全与健壮性（代理信任、请求体上限、健康检查）`
   - `docs: v1.2 补充单元测试与版本迭代记录`
5. **GitHub**：新建公开仓库，HTTPS 推送使用个人访问令牌（PAT），令牌不要写入仓库；`.env.example` 只保留占位符。

## 5. 验收对照表

### 功能需求

| 编号 | 验收判据 | 实现与证据 |
| --- | --- | --- |
| F1 昵称登录 | 10 并发同一昵称仅 1 次成功，账号表 1 行 | `SADD chat:online` 原子闸门；`docs/test-results/concurrency.json`：成功 1、被拒 9、账号行 1 |
| F2 会话保持 | 删除令牌后访问聊天室跳登录页 | 令牌 30 分钟滑动过期；`concurrency.json`：删除令牌后 302 → `/login` |
| F3 消息展示 | 进入聊天室显示最近 20 条 | `/api/messages` 读 `chat:hot` 前 20 条；截图 `02-聊天室.png` |
| F4 发送与限流 | 单条 ≤500 字，120 秒内重复内容被拒并提示秒数 | `SET NX EX`；`concurrency.json`：首次 200、重复 429、剩余 120 秒 |
| F5 在线用户 | 显示人数与昵称，登出消失，10 分钟无活动离线 | `chat:online` + `chat:active` + 60 秒清理线程；`concurrency.json`：2 人→登出后 1 人 |
| F6 历史翻页 | 每页 20 条，向前翻，到最早有提示 | 主键游标分页；`performance.json`：3 页 60 条、ID 不重复且严格递减 |
| F7 容量控制 | 热窗口不超过 200 条 | `LTRIM 0 199`；`performance.json`：发 1010 条后热窗口 200 |

### 非功能需求

| 编号 | 验收判据 | 实测 |
| --- | --- | --- |
| N1 并发正确性 | 10 线程×10 轮，昵称唯一、限流准确 | 并发登录成功 1/10，账号 1 行；重复内容 429 |
| N2 响应时间 | 发送 P95 ≤100ms，且不随历史量增长 | P95 6.66ms；前 100 条 P95 6.21ms、后 100 条 6.93ms |
| N3 落地时延 | 发送到进入 MySQL ≤3 秒 | 归档时延 P95 528.2ms，最大 528.2ms |
| N4 可恢复性 | 清空 Redis 可脚本重建，与 MySQL 差异 0 | 重建后昵称差异 0、热消息差异 0；见 `fault_drill.txt` |

### 交付需求

| 编号 | 要求 | 状态 |
| --- | --- | --- |
| D1 | GitHub 仓库、README、.gitignore、≥6 次有效提交 | 本地仓库已整理为 12 次规范提交（feat/refactor/docs 前缀）；已推送到 GitHub |
| D2 | 建库建表脚本，放 sql 目录可直接执行 | `sql/schema.sql`、`sql/create_user.sql` |
| D3 | 架构图、六条数据流向、表与 key 清单、一致性策略 | `docs/架构图.png`、`docs/架构与数据架构说明.md` |
| D4 | Trae 过程证据：编辑/终端、源代码管理、仓库页、AI 对话 | 见 `docs/Trae过程证据说明.md`（需本人补自己的 Trae 截图） |

## 6. GitHub 交付

仓库名必须为 `班级-完整学号-姓名-chatroom`（例：`24大数据1班-2024xxxxxx-张三-chatroom`），可见性选择 **Public**。本地目录名不影响推送，但建议一起改；在项目上一级目录执行：

```bash
mv 项目一-Redis聊天室-chatroom 24大数据1班-2024xxxxxx-张三-chatroom
```

改名后在 Trae 中重新打开该目录，`.git` 与提交历史不受影响。

推送步骤（新建公开仓库、HTTPS remote、Fine-grained PAT 创建、push 时用 PAT 当密码、403/认证失败排查、验收截图清单）见 [docs/推送到GitHub操作说明.md](docs/推送到GitHub操作说明.md)。

验收需提交：**GitHub 仓库链接**、**最后一次推送后的提交列表截图**、**GitHub 仓库中 `src/`、`sql/`、`docs/` 等目录与本地源码目录一致的截图**。

## 7. 已知边界

- 使用 Flask 开发服务器，适合课程演示和 50 人以内；生产环境应换 WSGI 服务器。
- MySQL 连接按请求创建，未做连接池；50 人规模足够。Redis 使用连接池。
- MySQL 停机期间只保证热消息可读、消息可继续发送；历史分页会返回 503，这是有意的降级。
- 归档采用写后异步，存在约 1 秒的未落库窗口，报告中已量化。

## 8. 版本迭代记录

首次交付后按老师要求继续迭代两次，详细变更见 [CHANGELOG.md](CHANGELOG.md)：

| 版本 | 内容 |
| --- | --- |
| v1.1.0 | 安全与健壮性：代理信任开关、请求体上限、安全响应头、Cookie Secure、`/healthz` 探活 |
| v1.2.0 | 测试与交付文档：新增 `tests/` 单元测试、更新记录与版本说明 |

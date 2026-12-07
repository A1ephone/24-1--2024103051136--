# Trae 过程证据说明

> 说明：本文件用于整理 D4 要求的过程证据。项目代码、运行截图、测试输出都在本仓库中，均为实际运行结果；Trae 编辑器界面、源代码管理面板和 GitHub 仓库页的截图需要本人打开 Trae/浏览器后补拍，按下面的清单插入对应位置即可。请不要使用他人的截图。

## 1. 环境搭建与启动（需补拍）

| 编号 | 截图内容 | 建议拍摄位置 |
| --- | --- | --- |
| T1 | Trae 打开项目根目录，左侧文件树完整 | 打开本目录后截全窗口 |
| T2 | 内置终端执行 `python -m venv .venv`、`pip install -r requirements.txt` | 终端输出“Successfully installed …” |
| T3 | 内置终端执行 `mysql -u root -p < sql/schema.sql` 和 `redis-server` | 能看到建表与 `PONG` |
| T4 | 内置终端执行 `python run.py`，出现 `Running on http://127.0.0.1:5000` | 启动日志 |

## 2. 编码与调试（需补拍）

| 编号 | 截图内容 | 说明 |
| --- | --- | --- |
| T5 | Trae 编辑器中的 `src/services/realtime.py` | 展示 `SADD` 登录闸门、`SET NX EX` 限流 |
| T6 | Trae 编辑器中的 `src/services/archive.py` | 展示批量归档与失败回队 |
| T7 | 把报错贴给 AI 对话的窗口 | 可截下文的 3 个真实问题 |
| T8 | 修改前后对比 | 例如 `.env` 加载路径的修复 |

## 3. 版本管理（需补拍）

| 编号 | 截图内容 | 说明 |
| --- | --- | --- |
| T9 | Trae 源代码管理面板的提交列表 | 应能看到 12 次提交，前缀为 feat/refactor/docs |
| T10 | 某次提交的 diff 预览 | 任选一次 feat 提交 |
| T11 | GitHub 仓库首页 | 仓库名建议 `班级-学号-姓名-chatroom` |
| T12 | GitHub 提交记录页 | 与本地 `git log` 一致 |

## 4. 实际开发中遇到的问题与 AI 对话摘要

以下问题是本项目开发过程中真实出现并已修复的，可作为 AI 对话记录的素材：

1. **导入错误**：`ImportError: cannot import name 'persistence' from 'src'`。
   原因：`persistence.py` 放在 `src/services/` 下，代码却写成 `from src import persistence`。
   处理：改为 `from src.services import persistence`，并检查 `app.py`、`realtime.py`、`archive.py` 和测试脚本的导入。
2. **历史消息 503、页面显示降级**：登录和发消息都正常，但 `/api/history` 返回“MySQL 连接失败”。
   原因：`src/config.py` 里 `BASE_DIR` 取成了 `src/`，导致 `.env` 没被加载，MySQL 密码为空。
   处理：把 `BASE_DIR` 改为项目根目录，重新验证 `upsert_account` 和 `history`。
3. **截图脚本登录被拒（409）**：昵称“小明”已在演示数据脚本中保持在线。
   原因：在线集合把“小明”占住了，截图脚本再次登录被原子闸门拒绝。
   处理：演示数据脚本结束时让“小明”登出，保留小红、阿杰在线，截图脚本再登录“小明”。
4. **热窗口回填顺序**：最初直接按“新→旧”顺序 `LPUSH`，导致最旧的消息跑到表头。
   处理：把 MySQL 查询结果倒过来（旧→新）逐条 `LPUSH`，并用 `LTRIM 0 199` 控长；在 `perf_test.py` 中验证 1010 条后热窗口仍为 200。

## 5. 实际命令与输出（可直接作为终端证据）

完整输出见：

- `docs/test-results/concurrency.json`：并发登录、限流、会话、在线
- `docs/test-results/performance.json`：发送时延、归档时延、历史分页
- `docs/test-results/fault_drill.txt`：MySQL 停机、Redis 清空与恢复演练

关键命令：

```bash
python run.py
python scripts/concurrency_test.py
python scripts/perf_test.py
python scripts/rebuild_redis.py
python scripts/check_consistency.py
python scripts/seed_demo.py
python scripts/screenshot_demo.py
```

## 6. 真实运行截图（已生成）

以下截图由无头 Chromium 实际访问本项目生成，可直接用于报告：

- `docs/screenshots/01-登录页.png`
- `docs/screenshots/02-聊天室.png`
- `docs/screenshots/03-历史消息.png`
- `docs/架构图.png`

## 7. 提交记录

执行 `git log --oneline` 可得到本仓库的提交历史；报告第 6 部分已按实际提交整理。推送到 GitHub 后，用 T11/T12 补上仓库页和提交列表截图即可。

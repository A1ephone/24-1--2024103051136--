# 推送到自己的 GitHub：逐步操作说明

本说明对应实训指导书「4.2 GitHub 交付要求」。按顺序执行即可把本仓库推到自己的 GitHub 账号，并准备验收截图。

> 约定：下文 `<你的用户名>` 换成 GitHub 用户名，`<仓库名>` 换成 `班级-完整学号-姓名-chatroom`，例如 `24大数据1班-2024xxxxxx-张三-chatroom`。

---

## 0. 推送前自检

```bash
# 进入项目根目录（目录名可以用现在的名字，也可以先改名）
cd 项目一-Redis聊天室-chatroom

# 1) 确认 .env 没有被跟踪，只应有 .env.example
git ls-files | grep -i env
# 期望输出只有：.env.example

# 2) 确认工作区干净
git status

# 3) 确认提交历史（应不少于 6 条，前缀为 feat/fix/docs/refactor）
git log --oneline

# 4) 检查是否残留真实口令（.env 不应被跟踪）
grep -rn "MYSQL_PASSWORD" --exclude-dir=.git . || true
```

如果需要改本地目录名（可选，GitHub 仓库名才是硬性要求）：

```bash
cd ..
mv 项目一-Redis聊天室-chatroom 24大数据1班-2024xxxxxx-张三-chatroom
cd 24大数据1班-2024xxxxxx-张三-chatroom
```

改名后 `.git` 和全部提交历史都会保留，用 Trae 重新打开新目录即可。

---

## 1. 在 GitHub 新建公开仓库

1. 登录 GitHub，右上角 **+** → **New repository**。
2. **Repository name** 填 `班级-完整学号-姓名-chatroom`，必须与要求一致。
3. **Description** 可填「Redis 聊天室实训项目」。
4. 可见性选择 **Public**（指导书默认公开）。
5. **不要**勾选 “Add a README file”“Add .gitignore”“Choose a license”，保持空仓库，避免与本地历史冲突。
6. 点击 **Create repository**，复制页面上的 HTTPS 地址：
   `https://github.com/<你的用户名>/<仓库名>.git`

> 如果误建成了私有仓库，可在 **Settings → General → Danger Zone → Change visibility** 改为 Public。

---

## 2. 配置本地 Git 身份并关联 HTTPS remote

```bash
# 只需配置一次；邮箱建议用 GitHub 账号邮箱
git config user.name  "你的姓名"
git config user.email "你的邮箱"

# 当前分支若不是 main，可改为 main（GitHub 默认分支）
git branch -M main

# 关联 HTTPS remote（不要在这里写令牌！）
git remote add origin https://github.com/<你的用户名>/<仓库名>.git

# 如果之前已有 origin，先改地址
# git remote set-url origin https://github.com/<你的用户名>/<仓库名>.git

git remote -v
```

---

## 3. 创建 Fine-grained personal access token（PAT）

GitHub 已不支持用账号密码推送，必须使用 PAT。

1. 右上角头像 → **Settings**。
2. 左侧最下方 → **Developer settings**。
3. **Personal access tokens** → **Fine-grained tokens** → **Generate new token**。
4. 填写：
   - **Token name**：如 `chatroom-push`
   - **Expiration**：7 天或 30 天（验收结束即可删除）
   - **Resource owner**：选择你自己的账号
   - **Repository access**：`Only select repositories` → 选中刚建的仓库（或选 `All repositories`）
5. **Repository permissions** 只需要：
   - **Contents** → **Read and write**（推送代码必需）
   - **Metadata** → **Read-only**（勾选 Contents 后会自动带上）
6. 点击 **Generate token**，立即复制 `github_pat_` 开头的令牌。
   **令牌只显示一次**，关掉页面后就看不到了。

> 如果推送时还要改仓库设置，可额外给 **Administration: Read and write**，但一般不需要。
> 组织仓库可能还需要在组织侧批准该 token，或完成 SSO 授权。

---

## 4. 推送：用户名填 GitHub 用户名，密码填 PAT

```bash
git push -u origin main
```

终端提示时：

```text
Username for 'https://github.com': <你的用户名>
Password for 'https://<你的用户名>@github.com': <粘贴 PAT，回车>
```

注意：

- **Password 处粘贴的是 PAT，不是 GitHub 登录密码**。输入时终端不显示字符，属正常现象。
- 如果开了两步验证（2FA），也必须用 PAT。
- 第一次推送成功后，后续 `git push` 会使用系统凭据管理器缓存，无需重复输入。

推送成功后检查：

```bash
git log --oneline --decorate -10
git status
```

浏览器打开 `https://github.com/<你的用户名>/<仓库名>`，应能看到 README、`src/`、`sql/`、`docs/` 和提交记录。

---

## 5. 403 / 认证失败排查

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `remote: Support for password authentication was removed` | 用了账号密码 | 改用 PAT 作为密码 |
| `remote: Permission to <user>/<repo>.git denied to <user>`（403） | PAT 没有该仓库的 Contents 写权限，或 token 属于别的账号 | 重新生成 token，Repository access 选中该仓库，Contents 设为 Read and write |
| `403` 且仓库属于组织 | 组织启用了 SSO 或未批准 Fine-grained token | 在组织设置里批准 token，或完成 SSO 授权 |
| `remote: Repository not found` | 用户名/仓库名拼错，或私有仓库无权限 | 核对 `git remote -v` 的地址；确认仓库是 Public 或 token 有权限 |
| `fatal: Authentication failed` / `401 Bad credentials` | token 过期、复制不完整、带了空格或换行 | 重新复制完整 PAT；必要时重新生成 |
| `fatal: could not read Username for 'https://github.com'` | 非交互终端或没有凭据管理器 | 在 Trae 内置终端/PowerShell/Git Bash 中手动执行 push |
| `! [rejected] main -> main (non-fast-forward)` | 远端有本地没有的提交（如建库时勾了 README） | `git pull --rebase origin main` 后再次 push |
| `src refspec main does not match any` | 本地分支还叫 master 或没有提交 | `git branch -M main`，确认 `git log` 有提交 |
| `GH013: Repository rule violations` / 文件超过 100MB | 大文件被 GitHub 拒绝 | 删除大文件或改用 Git LFS；本项目 docx/png 均远小于限制 |
| 中文文件名显示为 `\346\226\207...` | Git 默认转义 | `git config --global core.quotepath false` |

排查顺序建议：

```bash
git remote -v                 # 地址是否正确
git status                    # 是否有未提交内容
git log --oneline -5          # 是否有提交
git config --get credential.helper
```

仍失败时，可临时用 `GIT_CURL_VERBOSE=1 git push` 查看 HTTP 状态码；确认是 401 还是 403，再对照上表。

> **安全提醒**：不要把 PAT 写进 `git remote` 地址、`.env`、脚本或 README。
> 错误示例：`https://<用户名>:github_pat_xxx@github.com/...`。
> 如果不小心这样做了：立即执行 `git remote set-url origin https://github.com/<用户名>/<仓库名>.git`，并到 GitHub 删除该 token 重新生成。
> 验收结束后建议直接 **Revoke** 该 PAT。

---

## 6. 验收材料：需要截哪几张图

按指导书 4.2，至少准备以下截图（建议 PNG，清晰可读）：

| 编号 | 截图内容 | 关键要看到 |
| --- | --- | --- |
| G1 | GitHub 仓库首页 | 仓库名 `班级-学号-姓名-chatroom`、**Public** 标识、README 渲染 |
| G2 | 提交列表页（Commits） | 最后一次推送后的提交列表，≥6 条，信息带 `feat:` / `fix:` / `docs:` / `refactor:` |
| G3 | 仓库根目录文件列表 | 能看到 `README.md`、`src/`、`sql/`、`docs/`、`.gitignore`、`.env.example` |
| G4 | 仓库 `src/` 目录页 | 与本地源码目录结构一致（app.py、config.py、cache.py、db.py、services/） |
| G5 | 本地 `git log --oneline` 终端截图 | 与 G2 的提交列表一致 |
| G6 | 本地项目目录 + GitHub 页面同屏或并排 | 证明「与源码目录一致」 |
| G7 | 推送成功终端输出（可选） | 看到 `branch 'main' set up to track ...` |
| G8 | PAT 设置页（可选） | 令牌值必须打码，只展示权限配置 |

截图后建议放入 `docs/screenshots/`（可选提交）或直接插入实训报告。注意不要把 PAT、密码等敏感信息截进去。

---

## 7. 最终核对清单

- [ ] 仓库名为 `班级-完整学号-姓名-chatroom`，可见性为 Public
- [ ] 根目录含 `README.md`、`src/`、`sql/`、`docs/`、`.gitignore`
- [ ] `.env.example` 已提交，`.env` 未提交（`git ls-files` 可验证）
- [ ] 提交历史 ≥6 条，前缀为 `feat:` / `fix:` / `docs:` / `refactor:`
- [ ] 推送使用 HTTPS + PAT，令牌未写入任何文件
- [ ] 已截取仓库首页、提交列表、源码目录对比图
- [ ] 验收完成后撤销（Revoke）临时 PAT

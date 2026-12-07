# 更新记录

本项目在首次交付后按老师要求继续迭代两次，记录如下。

## v1.2.0（2026-12-07）—— 测试与交付文档

- 新增 `tests/test_validation.py`：覆盖昵称、消息内容校验和限流 key 生成，不依赖真实 MySQL/Redis 连接。
- 新增本更新记录，补充版本迭代说明。
- README 增加版本迭代章节、健康检查说明与新的提交记录。

## v1.1.0（2026-12-07）—— 安全与健壮性

- 安全：`X-Forwarded-For` 默认不再采信，新增 `TRUST_PROXY_HEADERS` 开关，避免客户端伪造审计 IP。
- 安全：限制请求体大小为 16 KB（可配置），超限返回 413，避免超大 JSON 占用内存。
- 安全：新增 `X-Content-Type-Options`、`X-Frame-Options`、`Referrer-Policy` 响应头；Cookie 支持 `Secure`（`COOKIE_SECURE`）。
- 运维：新增 `GET /healthz` 探活接口，同时检查 Redis 与 MySQL，异常时返回 503。
- 配置：`.env.example` 补充部署与安全相关变量。

## v1.0.0（首次交付）

- 完成昵称登录、会话保持、消息收发、重复内容限流、在线用户、历史消息分页、热冷分层与异步归档。
- 交付源码、建库建表脚本、架构与数据架构说明、测试结果、运行截图和实训报告。

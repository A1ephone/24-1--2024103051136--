-- ============================================================
-- 创建最小权限的数据库账号（用 root 执行一次）
-- 执行：mysql -u root -p < sql/create_user.sql
-- 注意：把下面的 CHANGE_ME 换成你自己的密码，并在 .env 中保持一致。
--       不要把真实密码提交到 GitHub，.env 已被 .gitignore 忽略。
-- ============================================================

CREATE USER IF NOT EXISTS 'chat'@'%' IDENTIFIED BY 'CHANGE_ME';
GRANT SELECT, INSERT, UPDATE, DELETE ON chatroom.* TO 'chat'@'%';
FLUSH PRIVILEGES;

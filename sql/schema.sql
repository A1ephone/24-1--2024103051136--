-- ============================================================
-- 项目一：Redis 聊天室 —— 建库建表脚本
-- 适用：MySQL 8.0（InnoDB + utf8mb4）
-- 执行：mysql -u root -p < sql/schema.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS chatroom
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE chatroom;

-- 账号表：昵称唯一约束是“昵称不重复”的最终裁决
CREATE TABLE IF NOT EXISTS account (
  id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  nickname      VARCHAR(32)     NOT NULL COMMENT '昵称',
  created_at    DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  last_login_at DATETIME(3)     NULL COMMENT '最近登录时间',
  status        TINYINT         NOT NULL DEFAULT 1 COMMENT '1正常 0禁用',
  PRIMARY KEY (id),
  UNIQUE KEY uk_account_nickname (nickname)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='账号表';

-- 消息表：idem_key 唯一索引保证重复归档被丢弃
-- 主键 id 同时充当消息序号，(nickname, id) 复合索引用于按昵称翻消息
CREATE TABLE IF NOT EXISTS message (
  id        BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  idem_key  CHAR(32)        NOT NULL COMMENT '幂等键，与 Redis 消息体共用',
  nickname  VARCHAR(32)     NOT NULL COMMENT '昵称（冗余存储，读历史不关联账号表）',
  content   VARCHAR(500)    NOT NULL COMMENT '消息内容',
  sent_at   DATETIME(3)     NOT NULL COMMENT '发送时间',
  PRIMARY KEY (id),
  UNIQUE KEY uk_message_idem (idem_key),
  KEY idx_message_sent (sent_at),
  KEY idx_message_nick_id (nickname, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='历史消息表';

-- 审计表：登录、登出留痕
CREATE TABLE IF NOT EXISTS audit_log (
  id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  nickname   VARCHAR(32)     NOT NULL,
  action     VARCHAR(16)     NOT NULL COMMENT 'login 或 logout',
  ip         VARCHAR(45)     NOT NULL COMMENT '来源 IP，兼容 IPv6',
  created_at DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_audit_nick_time (nickname, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='登录审计表';

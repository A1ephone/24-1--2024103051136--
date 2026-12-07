"""Redis 客户端与 key 统一登记。

指导书要求：key 命名统一前缀，并在文档中登记。
本文件就是代码侧的“登记表”，所有 key 都只能从这里生成。
"""
import hashlib

import redis

from src.config import REDIS_CONFIG


# 连接池：整个进程复用一个池，避免每次请求都重新建 TCP 连接
_pool = redis.ConnectionPool(
    host=REDIS_CONFIG["host"],
    port=REDIS_CONFIG["port"],
    db=REDIS_CONFIG["db"],
    decode_responses=True,
    max_connections=20,
)
r = redis.Redis(connection_pool=_pool)

PREFIX = "chat:"

# 指导书要求的六类 key（另有两条辅助 key）
KEY_NICKNAMES = PREFIX + "nicknames"          # Set  已注册昵称，原子去重
KEY_TOKEN = PREFIX + "token:"                 # String 会话令牌，带过期时间
KEY_HOT = PREFIX + "hot"                      # List 最近 200 条热消息
KEY_ONLINE = PREFIX + "online"                # Set  在线昵称
KEY_ACTIVE = PREFIX + "active"                # Hash 昵称 -> 最近活跃时间戳
KEY_FLOOD = PREFIX + "flood:"                 # String 重复内容限制，120 秒
# 辅助 key
KEY_ARCHIVE_QUEUE = PREFIX + "archive:queue"  # List 等待归档到 MySQL 的消息
KEY_PENDING_ACCOUNTS = PREFIX + "pending:accounts"  # Set 降级期间新注册的昵称


def token_key(token):
    return KEY_TOKEN + token


def flood_key(nickname, content):
    """同一昵称 + 同一内容生成一个固定 key，内容用 MD5 缩短。"""
    digest = hashlib.md5(content.encode("utf-8")).hexdigest()
    return KEY_FLOOD + nickname + ":" + digest

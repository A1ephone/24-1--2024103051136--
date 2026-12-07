"""实时服务层（Redis）：昵称占位、令牌、热消息窗口、刷屏判定、在线集合。

原则：所有“先判断再写入”的动作都用一条 Redis 原子命令完成，
不做“先 GET 再 SET”的应用层判断。
"""
import json
import secrets
import time
from datetime import datetime

from src import cache
from src.services import persistence
from src.config import (
    FIRST_SCREEN,
    FLOOD_WINDOW,
    HOT_LIMIT,
    MESSAGE_MAX,
    NICK_MAX,
    ONLINE_TIMEOUT,
    SESSION_TTL,
)

r = cache.r


def _now_ts():
    return int(time.time())


def _now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def validate_nickname(nickname):
    nickname = (nickname or "").strip()
    if not nickname:
        return False, "昵称不能为空", nickname
    if len(nickname) > NICK_MAX:
        return False, "昵称最多 %d 个字符" % NICK_MAX, nickname
    return True, "", nickname


def validate_content(content):
    content = (content or "").strip()
    if not content:
        return False, "消息内容不能为空", content
    if len(content) > MESSAGE_MAX:
        return False, "单条消息不能超过 %d 字" % MESSAGE_MAX, content
    return True, "", content


def touch(nickname):
    """刷新活跃时间，供在线超时清理使用。"""
    r.hset(cache.KEY_ACTIVE, nickname, _now_ts())


def login(nickname, ip):
    """昵称登录。

    用 SADD 在线集合作为“同一昵称只能有一个会话”的原子闸门：
    并发 10 次登录同一昵称时，只有 1 次能成功。
    """
    if not r.sadd(cache.KEY_ONLINE, nickname):
        return False, "该昵称已在线，请更换昵称或等待超时"
    try:
        # 昵称占用集合：新昵称返回 1；Redis 被清空时返回 1 也安全，
        # 因为 MySQL 的昵称唯一索引才是最终裁决
        r.sadd(cache.KEY_NICKNAMES, nickname)
        if not persistence.upsert_account(nickname):
            # MySQL 不可用：降级放行，先记到待补写集合
            r.sadd(cache.KEY_PENDING_ACCOUNTS, nickname)
        token = secrets.token_urlsafe(24)
        r.set(cache.token_key(token), nickname, ex=SESSION_TTL)
        touch(nickname)
        persistence.write_audit(nickname, "login", ip)
        return True, token
    except Exception:
        r.srem(cache.KEY_ONLINE, nickname)
        raise


def check_token(token):
    """校验令牌并滑动续期；同时刷新活跃时间。"""
    if not token:
        return None
    nickname = r.get(cache.token_key(token))
    if not nickname:
        return None
    r.expire(cache.token_key(token), SESSION_TTL)
    touch(nickname)
    r.sadd(cache.KEY_ONLINE, nickname)
    return nickname


def logout(nickname, token):
    if token:
        r.delete(cache.token_key(token))
    r.srem(cache.KEY_ONLINE, nickname)
    r.hdel(cache.KEY_ACTIVE, nickname)
    persistence.write_audit(nickname, "logout", "-")


def send_message(nickname, content):
    """发送消息：先原子限流，再写 Redis 热窗口与归档队列，立即返回。

    返回 (True, {"message": ...}) 或 (False, {"code": ..., ...})。
    """
    flood = cache.flood_key(nickname, content)
    # SET NX EX 一条命令完成“判断是否重复 + 占位 + 设置过期”
    if not r.set(flood, "1", nx=True, ex=FLOOD_WINDOW):
        ttl = r.ttl(flood)
        return False, {"code": "flood", "retry_after": max(int(ttl), 1)}

    message = {
        "idem_key": secrets.token_hex(16),  # 幂等键：Redis 与 MySQL 共用同一个值
        "nickname": nickname,
        "content": content,
        "sent_at": _now_str(),
    }
    payload = json.dumps(message, ensure_ascii=False)

    pipe = r.pipeline(transaction=True)
    pipe.lpush(cache.KEY_HOT, payload)          # 新消息放表头
    pipe.ltrim(cache.KEY_HOT, 0, HOT_LIMIT - 1)  # 只保留最近 200 条
    pipe.lpush(cache.KEY_ARCHIVE_QUEUE, payload)  # 交给归档 Worker 异步落库
    pipe.execute()
    return True, {"message": message}


def read_hot(limit=FIRST_SCREEN):
    """读热消息；缓存为空时回源 MySQL，但只回填最近 200 条。"""
    raw_items = r.lrange(cache.KEY_HOT, 0, limit - 1)
    if raw_items:
        return [json.loads(item) for item in raw_items]

    rows = persistence.latest_messages(HOT_LIMIT)
    if not rows:
        return []

    # rows 是“新 -> 旧”，倒过来逐条 LPUSH，最后最新一条在表头
    pipe = r.pipeline(transaction=True)
    pipe.delete(cache.KEY_HOT)
    for row in reversed(rows):
        pipe.lpush(cache.KEY_HOT, json.dumps(row, ensure_ascii=False))
    pipe.ltrim(cache.KEY_HOT, 0, HOT_LIMIT - 1)
    pipe.execute()

    raw_items = r.lrange(cache.KEY_HOT, 0, limit - 1)
    return [json.loads(item) for item in raw_items]


def prune_online():
    """清理 10 分钟没有活动的在线用户。"""
    now = _now_ts()
    active = r.hgetall(cache.KEY_ACTIVE)
    stale = [nick for nick, ts in active.items() if now - int(ts) > ONLINE_TIMEOUT]
    # active 里没有记录的在线成员也一并清理
    for nick in r.smembers(cache.KEY_ONLINE):
        if nick not in active:
            stale.append(nick)
    if stale:
        r.srem(cache.KEY_ONLINE, *set(stale))
        r.hdel(cache.KEY_ACTIVE, *set(stale))
    return stale


def list_online():
    prune_online()
    return sorted(r.smembers(cache.KEY_ONLINE))


def hot_length():
    return int(r.llen(cache.KEY_HOT))

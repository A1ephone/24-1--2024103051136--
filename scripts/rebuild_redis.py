"""Redis 重建脚本：昵称集合 + 最近 200 条热消息。

使用场景：Redis 被清空、被误删 key、或需要验证“缓存可从 MySQL 重建”。
用法：python scripts/rebuild_redis.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src import cache  # noqa: E402
from src.services import persistence  # noqa: E402
from src.config import HOT_LIMIT  # noqa: E402
from src.services import archive  # noqa: E402

r = cache.r


def drain_archive_queue(max_rounds=200):
    """先把归档队列写空，保证重建依据的是完整的历史数据。"""
    for _ in range(max_rounds):
        if r.llen(cache.KEY_ARCHIVE_QUEUE) == 0:
            archive.repair_pending_accounts()
            return True
        if archive.archive_once() == 0:
            return False
    return r.llen(cache.KEY_ARCHIVE_QUEUE) == 0


def main():
    if not drain_archive_queue():
        print("归档队列未能写空（MySQL 可能不可用），请恢复数据库后重试。")
        return 1

    nicknames = persistence.all_nicknames()
    messages = persistence.latest_messages(HOT_LIMIT)
    if nicknames is None or messages is None:
        print("无法从 MySQL 读取数据，请检查数据库连接。")
        return 1

    pipe = r.pipeline(transaction=True)
    pipe.delete(cache.KEY_NICKNAMES, cache.KEY_HOT)
    if nicknames:
        pipe.sadd(cache.KEY_NICKNAMES, *nicknames)
    for message in reversed(messages):  # 旧 -> 新，最后最新的在表头
        pipe.lpush(cache.KEY_HOT, json.dumps(message, ensure_ascii=False))
    pipe.ltrim(cache.KEY_HOT, 0, HOT_LIMIT - 1)
    pipe.execute()

    redis_nicknames = r.smembers(cache.KEY_NICKNAMES)
    redis_hot = [json.loads(item) for item in r.lrange(cache.KEY_HOT, 0, -1)]
    db_keys = {m["idem_key"] for m in messages}
    redis_keys = {m["idem_key"] for m in redis_hot}

    report = {
        "MySQL账号数": len(nicknames),
        "Redis昵称集合数": len(redis_nicknames),
        "昵称差异数": len(set(nicknames) ^ redis_nicknames),
        "MySQL最近消息数": len(messages),
        "Redis热窗口长度": len(redis_hot),
        "热消息差异数": len(db_keys ^ redis_keys),
        "在线/令牌": "属于易失状态，不重建，用户重新登录即可",
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["昵称差异数"] == 0 and report["热消息差异数"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())

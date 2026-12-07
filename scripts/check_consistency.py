"""一致性对账脚本：比较 Redis 与 MySQL 的关键数据。

用法：python scripts/check_consistency.py
输出：JSON，差异为 0 表示一致。
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src import cache  # noqa: E402
from src.services import persistence  # noqa: E402
from src.config import HOT_LIMIT  # noqa: E402

r = cache.r


def main():
    db_nicknames = persistence.all_nicknames()
    db_messages = persistence.latest_messages(HOT_LIMIT)
    total = persistence.count_messages()
    if db_nicknames is None or db_messages is None or total is None:
        print("MySQL 不可用，无法对账。")
        return 1

    redis_nicknames = r.smembers(cache.KEY_NICKNAMES)
    redis_hot = [json.loads(item) for item in r.lrange(cache.KEY_HOT, 0, -1)]
    queue_len = r.llen(cache.KEY_ARCHIVE_QUEUE)

    db_keys = {m["idem_key"] for m in db_messages}
    redis_keys = {m["idem_key"] for m in redis_hot}

    report = {
        "账号表行数": len(db_nicknames),
        "Redis昵称集合数": len(redis_nicknames),
        "昵称差异": sorted(set(db_nicknames) ^ redis_nicknames),
        "MySQL消息总数": total,
        "Redis热窗口长度": len(redis_hot),
        "热窗口上限": HOT_LIMIT,
        "热消息差异数": len(db_keys ^ redis_keys),
        "待归档队列长度": queue_len,
        "在线人数": len(r.smembers(cache.KEY_ONLINE)),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    ok = (
        not report["昵称差异"]
        and report["热消息差异数"] == 0
        and report["Redis热窗口长度"] <= HOT_LIMIT
        and queue_len == 0
    )
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())

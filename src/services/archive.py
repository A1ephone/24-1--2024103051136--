"""归档机制与后台任务。

1) 归档 Worker：把 Redis 归档队列里的消息批量、幂等地写入 MySQL；
2) 在线清理 Worker：定期把 10 分钟无活动的人移出在线集合。
"""
import json
import logging
import threading
import time

from src import cache
from src.services import persistence
from src.config import ARCHIVE_BATCH, ARCHIVE_INTERVAL, ONLINE_TIMEOUT

log = logging.getLogger("chatroom.archive")
r = cache.r


def repair_pending_accounts():
    """把 MySQL 降级期间只写进 Redis 的昵称补写进账号表。"""
    try:
        pending = r.smembers(cache.KEY_PENDING_ACCOUNTS)
    except Exception:
        return
    for nickname in pending:
        if persistence.repair_account(nickname):
            r.srem(cache.KEY_PENDING_ACCOUNTS, nickname)


def archive_once(max_batch=ARCHIVE_BATCH):
    """从队列尾部取最早的一批消息归档，成功返回条数。"""
    moved = []
    for _ in range(max_batch):
        raw = r.rpop(cache.KEY_ARCHIVE_QUEUE)
        if raw is None:
            break
        moved.append(raw)
    if not moved:
        repair_pending_accounts()
        return 0

    items = []
    for raw in moved:
        try:
            items.append(json.loads(raw))
        except json.JSONDecodeError:
            log.warning("丢弃无法解析的归档消息：%s", raw[:80])

    if not persistence.insert_messages(items):
        # 写库失败：按原顺序放回队尾，等下一轮重试
        for raw in reversed(moved):
            r.rpush(cache.KEY_ARCHIVE_QUEUE, raw)
        return 0

    repair_pending_accounts()
    return len(items)


def archive_worker(stop_event=None):
    stop_event = stop_event or threading.Event()
    while not stop_event.is_set():
        try:
            archive_once()
        except Exception as exc:  # Redis 抖动时不让线程退出
            log.warning("归档线程异常：%s", exc)
        stop_event.wait(ARCHIVE_INTERVAL)


def online_cleanup_worker(stop_event=None):
    """每 60 秒清理一次在线超时用户。"""
    stop_event = stop_event or threading.Event()
    from src.services import realtime

    while not stop_event.is_set():
        try:
            realtime.prune_online()
        except Exception as exc:
            log.warning("在线清理异常：%s", exc)
        stop_event.wait(60)


def start_workers():
    """在 run.py 中调用，启动两个守护线程。"""
    threading.Thread(target=archive_worker, name="archive-worker", daemon=True).start()
    threading.Thread(target=online_cleanup_worker, name="online-cleanup", daemon=True).start()
    log.info("后台线程已启动：归档间隔 %.1fs，在线超时 %ds", ARCHIVE_INTERVAL, ONLINE_TIMEOUT)

"""持久服务层（MySQL）：账号落库、消息归档、历史分页、登录审计。

这一层不参与毫秒级的限流判定，只处理“必须落盘、必须唯一”的数据。
所有函数都用 try/except 包住数据库异常，便于演示 MySQL 不可用时的降级。
"""
import time
from datetime import datetime

import pymysql

from src.db import connect

# 数据库不可用的标记：失败后 5 秒内不再反复重试，页面据此显示降级提示
_down_until = 0


def _mark_down():
    global _down_until
    _down_until = time.time() + 5


def _mark_ok():
    global _down_until
    _down_until = 0


def db_is_down():
    return time.time() < _down_until


def healthcheck():
    """健康检查：执行 SELECT 1，返回数据库是否可用。"""
    conn = None
    try:
        conn = connect()
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        _mark_ok()
        return True
    except pymysql.MySQLError:
        _mark_down()
        return False
    finally:
        if conn is not None:
            conn.close()


def _fmt_time(value):
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    return str(value)


def _row_to_message(row):
    return {
        "id": row["id"],
        "idem_key": row["idem_key"],
        "nickname": row["nickname"],
        "content": row["content"],
        "sent_at": _fmt_time(row["sent_at"]),
    }


def upsert_account(nickname):
    """账号不存在则插入；已存在只更新最近登录时间。返回 False 表示数据库不可用。"""
    conn = None
    try:
        conn = connect()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO account (nickname, created_at, last_login_at, status)
                VALUES (%s, NOW(3), NOW(3), 1)
                ON DUPLICATE KEY UPDATE last_login_at = NOW(3)
                """,
                (nickname,),
            )
        _mark_ok()
        return True
    except pymysql.MySQLError:
        _mark_down()
        return False
    finally:
        if conn is not None:
            conn.close()


def insert_messages(items):
    """批量归档消息。idem_key 上有唯一索引，INSERT IGNORE 保证重复归档被丢弃。"""
    if not items:
        return True
    conn = None
    try:
        conn = connect()
        rows = [
            (m["idem_key"], m["nickname"], m["content"], m["sent_at"])
            for m in items
        ]
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT IGNORE INTO message (idem_key, nickname, content, sent_at) "
                "VALUES (%s, %s, %s, %s)",
                rows,
            )
        _mark_ok()
        return True
    except pymysql.MySQLError:
        _mark_down()
        return False
    finally:
        if conn is not None:
            conn.close()


def latest_messages(limit):
    """取最近 limit 条消息（倒序）。失败返回 None，用来区分“空”和“库挂了”。"""
    conn = None
    try:
        conn = connect()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, idem_key, nickname, content, sent_at "
                "FROM message ORDER BY id DESC LIMIT %s",
                (limit,),
            )
            rows = cur.fetchall()
        _mark_ok()
        return [_row_to_message(row) for row in rows]
    except pymysql.MySQLError:
        _mark_down()
        return None
    finally:
        if conn is not None:
            conn.close()


def history(before_id, limit):
    """按主键游标向前翻页，避免 LIMIT offset 越翻越慢。

    返回 (items, has_more)；数据库不可用时返回 None。
    """
    conn = None
    try:
        conn = connect()
        with conn.cursor() as cur:
            if before_id:
                cur.execute(
                    "SELECT id, idem_key, nickname, content, sent_at "
                    "FROM message WHERE id < %s ORDER BY id DESC LIMIT %s",
                    (before_id, limit + 1),
                )
            else:
                cur.execute(
                    "SELECT id, idem_key, nickname, content, sent_at "
                    "FROM message ORDER BY id DESC LIMIT %s",
                    (limit + 1,),
                )
            rows = cur.fetchall()
        _mark_ok()
        has_more = len(rows) > limit
        items = [_row_to_message(row) for row in rows[:limit]]
        return items, has_more
    except pymysql.MySQLError:
        _mark_down()
        return None
    finally:
        if conn is not None:
            conn.close()


def write_audit(nickname, action, ip):
    """登录/登出审计。写失败只返回 False，不阻塞聊天主流程。"""
    conn = None
    try:
        conn = connect()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO audit_log (nickname, action, ip, created_at) "
                "VALUES (%s, %s, %s, NOW(3))",
                (nickname, action, ip[:45]),
            )
        _mark_ok()
        return True
    except pymysql.MySQLError:
        _mark_down()
        return False
    finally:
        if conn is not None:
            conn.close()


def all_nicknames():
    """用于 Redis 昵称集合重建。失败返回 None。"""
    conn = None
    try:
        conn = connect()
        with conn.cursor() as cur:
            cur.execute("SELECT nickname FROM account ORDER BY id")
            rows = cur.fetchall()
        _mark_ok()
        return [row["nickname"] for row in rows]
    except pymysql.MySQLError:
        _mark_down()
        return None
    finally:
        if conn is not None:
            conn.close()


def count_messages():
    conn = None
    try:
        conn = connect()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS c FROM message")
            row = cur.fetchone()
        _mark_ok()
        return int(row["c"])
    except pymysql.MySQLError:
        _mark_down()
        return None
    finally:
        if conn is not None:
            conn.close()


def count_accounts(nickname=None):
    conn = None
    try:
        conn = connect()
        with conn.cursor() as cur:
            if nickname is None:
                cur.execute("SELECT COUNT(*) AS c FROM account")
            else:
                cur.execute("SELECT COUNT(*) AS c FROM account WHERE nickname = %s", (nickname,))
            row = cur.fetchone()
        _mark_ok()
        return int(row["c"])
    except pymysql.MySQLError:
        _mark_down()
        return None
    finally:
        if conn is not None:
            conn.close()


def repair_account(nickname):
    """把降级期间只写进 Redis 的昵称补写进 MySQL。"""
    conn = None
    try:
        conn = connect()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT IGNORE INTO account (nickname, created_at, last_login_at, status) "
                "VALUES (%s, NOW(3), NOW(3), 1)",
                (nickname,),
            )
        _mark_ok()
        return True
    except pymysql.MySQLError:
        _mark_down()
        return False
    finally:
        if conn is not None:
            conn.close()

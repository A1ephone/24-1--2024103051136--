"""发送性能、归档时延与历史分页测试（需要先启动 python run.py）。

用法：python scripts/perf_test.py
"""
import json
import os
import statistics
import sys
import time
import uuid

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src import cache  # noqa: E402
from src.db import connect  # noqa: E402

BASE = os.environ.get("CHAT_BASE_URL", "http://127.0.0.1:5000")
NICK = "性能测试用户"
TOTAL = 1000
PROBES = 10
r = cache.r


def cleanup():
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM message WHERE nickname = %s", (NICK,))
            cur.execute("DELETE FROM audit_log WHERE nickname = %s", (NICK,))
            cur.execute("DELETE FROM account WHERE nickname = %s", (NICK,))
    finally:
        conn.close()
    r.srem(cache.KEY_NICKNAMES, NICK)
    r.srem(cache.KEY_ONLINE, NICK)
    r.hdel(cache.KEY_ACTIVE, NICK)
    for key in list(r.scan_iter("chat:flood:%s:*" % NICK)):
        r.delete(key)


def pct(values, p):
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round((p / 100.0) * (len(ordered) - 1))))
    return round(ordered[index], 2)


def archived_count():
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS c FROM message WHERE nickname = %s", (NICK,))
            return int(cur.fetchone()["c"])
    finally:
        conn.close()


def message_exists(idem_key):
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM message WHERE idem_key = %s", (idem_key,))
            return cur.fetchone() is not None
    finally:
        conn.close()


def main():
    cleanup()

    session = requests.Session()
    login = session.post(
        BASE + "/login", data={"nickname": NICK}, allow_redirects=False, timeout=10
    )
    if login.status_code != 302:
        print("登录失败，请确认 Flask 服务已启动。状态码：", login.status_code)
        return 1

    # ---------- 1. 归档时延：逐条发送后轮询 MySQL ----------
    lags = []
    for i in range(PROBES):
        content = "归档时延探针-%d-%s" % (i, uuid.uuid4().hex[:8])
        started = time.perf_counter()
        resp = session.post(BASE + "/api/send", json={"content": content}, timeout=10)
        if resp.status_code != 200:
            print("探针发送失败：", resp.status_code, resp.text)
            return 1
        idem_key = resp.json()["message"]["idem_key"]
        while True:
            if message_exists(idem_key):
                lags.append(round((time.perf_counter() - started) * 1000, 1))
                break
            if time.perf_counter() - started > 10:
                lags.append(10000.0)
                break
            time.sleep(0.05)

    # ---------- 2. 连续发送 1000 条，测量接口时延 ----------
    latencies = []
    errors = 0
    send_started = time.time()
    for i in range(TOTAL):
        content = "性能测试消息-%04d-%s" % (i, uuid.uuid4().hex[:6])
        started = time.perf_counter()
        resp = session.post(BASE + "/api/send", json={"content": content}, timeout=10)
        latencies.append((time.perf_counter() - started) * 1000)
        if resp.status_code != 200:
            errors += 1
    send_seconds = time.time() - send_started

    first_100 = latencies[:100]
    last_100 = latencies[-100:]

    # ---------- 3. 等待归档追平 ----------
    expected = TOTAL + PROBES
    wait_started = time.time()
    final_count = archived_count()
    while time.time() - wait_started < 60:
        final_count = archived_count()
        if final_count >= expected:
            break
        time.sleep(0.2)
    catch_up_seconds = round(time.time() - wait_started, 2)

    # ---------- 4. 热窗口长度 ----------
    hot_len = r.llen(cache.KEY_HOT)

    # ---------- 5. 历史分页：连续翻 3 页 ----------
    history_ids = []
    before_id = None
    page_times = []
    for _ in range(3):
        url = BASE + "/api/history"
        if before_id:
            url += "?before_id=%d" % before_id
        started = time.perf_counter()
        data = session.get(url, timeout=10).json()
        page_times.append(round((time.perf_counter() - started) * 1000, 2))
        items = data.get("items", [])
        history_ids.extend(item["id"] for item in items)
        before_id = data.get("next_before_id")

    # ---------- 6. 首屏读取 ----------
    first_screen_times = []
    for _ in range(20):
        started = time.perf_counter()
        session.get(BASE + "/api/messages", timeout=10)
        first_screen_times.append((time.perf_counter() - started) * 1000)

    report = {
        "测试时间": time.strftime("%Y-%m-%d %H:%M:%S"),
        "服务地址": BASE,
        "发送条数": TOTAL,
        "发送失败条数": errors,
        "发送总耗时秒": round(send_seconds, 2),
        "发送时延毫秒": {
            "P50": pct(latencies, 50),
            "P95": pct(latencies, 95),
            "P99": pct(latencies, 99),
            "最大": round(max(latencies), 2),
        },
        "前100条P95毫秒": pct(first_100, 95),
        "后100条P95毫秒": pct(last_100, 95),
        "归档时延毫秒": {
            "样本数": len(lags),
            "P50": pct(lags, 50),
            "P95": pct(lags, 95),
            "最大": round(max(lags), 1),
        },
        "归档追平耗时秒": catch_up_seconds,
        "MySQL中该用户消息数": final_count,
        "Redis热窗口长度": hot_len,
        "历史翻页": {
            "页数": 3,
            "条数": len(history_ids),
            "ID是否全部不同": len(history_ids) == len(set(history_ids)),
            "是否严格递减": all(
                history_ids[i] > history_ids[i + 1] for i in range(len(history_ids) - 1)
            ),
            "各页耗时毫秒": page_times,
        },
        "首屏读取P95毫秒": pct(first_screen_times, 95),
        "Redis内存占用": {
            "used_memory_human": r.info("memory").get("used_memory_human"),
            "热窗口条数": hot_len,
        },
        "中位数发送时延毫秒": round(statistics.median(latencies), 2),
    }
    out_dir = os.path.join(ROOT, "docs", "test-results")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "performance.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("结果已写入", out_path)
    return 0 if errors == 0 else 2


if __name__ == "__main__":
    sys.exit(main())

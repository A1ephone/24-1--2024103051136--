"""并发与功能验证脚本（需要先启动 python run.py）。

覆盖：
  1. 10 线程并发登录同一昵称，验证只有 1 次成功、账号表只有 1 行；
  2. 同一内容 120 秒内重复发送被拒绝；
  3. 在线列表与登出；
  4. 删除令牌后访问聊天室被踢回登录页。

用法：python scripts/concurrency_test.py
"""
import json
import os
import sys
import threading
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src import cache  # noqa: E402
from src.services import persistence  # noqa: E402
from src.db import connect  # noqa: E402

BASE = os.environ.get("CHAT_BASE_URL", "http://127.0.0.1:5000")
NICK_CONCURRENT = "并发测试昵称"
NICK_FLOOD = "限流测试昵称"
NICK_SECOND = "第二用户"
r = cache.r


def cleanup(nickname):
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM message WHERE nickname = %s", (nickname,))
            cur.execute("DELETE FROM audit_log WHERE nickname = %s", (nickname,))
            cur.execute("DELETE FROM account WHERE nickname = %s", (nickname,))
    finally:
        conn.close()
    r.srem(cache.KEY_NICKNAMES, nickname)
    r.srem(cache.KEY_ONLINE, nickname)
    r.hdel(cache.KEY_ACTIVE, nickname)
    for key in list(r.scan_iter("chat:flood:%s:*" % nickname)):
        r.delete(key)


def login(nickname):
    session = requests.Session()
    resp = session.post(
        BASE + "/login", data={"nickname": nickname}, allow_redirects=False, timeout=10
    )
    return session, resp


def test_concurrent_login():
    """10 轮，每轮 10 个线程同时登录同一个昵称。"""
    total_statuses = []
    rounds = []
    for round_no in range(1, 11):
        nickname = "并发测试昵称%d" % round_no
        cleanup(nickname)
        statuses = []
        barrier = threading.Barrier(10)

        def worker():
            barrier.wait()
            resp = requests.post(
                BASE + "/login",
                data={"nickname": nickname},
                allow_redirects=False,
                timeout=10,
            )
            statuses.append(resp.status_code)

        threads = [threading.Thread(target=worker) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        total_statuses.extend(statuses)
        rounds.append({
            "轮次": round_no,
            "成功次数(302)": statuses.count(302),
            "被拒次数(409)": statuses.count(409),
            "账号表行数": persistence.count_accounts(nickname),
        })
        cleanup(nickname)

    return {
        "轮数": 10,
        "每轮并发数": 10,
        "总请求数": len(total_statuses),
        "总成功次数(302)": total_statuses.count(302),
        "总被拒次数(409)": total_statuses.count(409),
        "每轮账号表行数是否都为1": all(r["账号表行数"] == 1 for r in rounds),
        "每轮结果": rounds,
    }


def test_flood_and_session():
    session_a, resp_a = login(NICK_FLOOD)
    session_b, resp_b = login(NICK_SECOND)
    result = {
        "两个昵称登录成功": resp_a.status_code == 302 and resp_b.status_code == 302,
    }

    first = session_a.post(BASE + "/api/send", json={"content": "重复内容验证"}, timeout=10)
    second = session_a.post(BASE + "/api/send", json={"content": "重复内容验证"}, timeout=10)
    result["首次发送状态"] = first.status_code
    result["重复发送状态"] = second.status_code
    result["重复发送提示剩余秒数"] = second.json().get("retry_after") if second.status_code == 429 else None

    online = session_b.get(BASE + "/api/online", timeout=10).json()
    result["在线人数(登录两人)"] = online.get("count")
    result["在线列表包含两人"] = NICK_FLOOD in online.get("users", []) and NICK_SECOND in online.get("users", [])

    chat = session_a.get(BASE + "/chat", allow_redirects=False, timeout=10)
    result["令牌有效时访问聊天室"] = chat.status_code
    no_token_session = requests.Session()
    no_token_session.cookies.update(session_a.cookies)
    no_token_session.cookies.clear()
    kicked = no_token_session.get(BASE + "/chat", allow_redirects=False, timeout=10)
    result["删除令牌后访问聊天室"] = kicked.status_code
    result["删除令牌后跳转地址"] = kicked.headers.get("Location")

    session_b.post(BASE + "/logout", allow_redirects=False, timeout=10)
    online_after = session_a.get(BASE + "/api/online", timeout=10).json()
    result["登出后在线人数"] = online_after.get("count")
    return result, session_a, session_b


def main():
    for nickname in (NICK_CONCURRENT, NICK_FLOOD, NICK_SECOND):
        cleanup(nickname)

    started = time.time()
    concurrent = test_concurrent_login()
    cleanup(NICK_CONCURRENT)

    functional, session_a, session_b = test_flood_and_session()
    # 清掉限流测试产生的数据；限流 key 未过期时也顺手删除
    cleanup(NICK_FLOOD)
    cleanup(NICK_SECOND)

    report = {
        "测试时间": time.strftime("%Y-%m-%d %H:%M:%S"),
        "服务地址": BASE,
        "并发登录": concurrent,
        "功能验证": functional,
        "耗时秒": round(time.time() - started, 2),
    }
    out_dir = os.path.join(ROOT, "docs", "test-results")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "concurrency.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("结果已写入", out_path)


if __name__ == "__main__":
    main()

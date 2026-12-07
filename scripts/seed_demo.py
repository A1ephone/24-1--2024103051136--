"""生成演示数据（会清空现有聊天数据，仅用于本地演示/截图）。

用法：python scripts/seed_demo.py
"""
import os
import sys
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src import cache  # noqa: E402
from src.db import connect  # noqa: E402

BASE = os.environ.get("CHAT_BASE_URL", "http://127.0.0.1:5000")
r = cache.r

DEMO = [
    ("小明", "大家上午好，今天下午的实训答辩准备得怎么样了？"),
    ("小红", "正在整理截图，Redis 和 MySQL 的数据已经对上了。"),
    ("阿杰", "我这边把重建脚本跑通了，清空 Redis 之后昵称和最近 200 条都能恢复。"),
    ("小明", "限流也测了，重复内容会提示剩余秒数。"),
    ("小红", "在线列表刷新挺快的，10 分钟不操作会自动离线。"),
    ("阿杰", "历史消息是从 MySQL 按主键往前翻的，每页 20 条。"),
    ("小红", "明白，那我把这些写进测试报告。"),
    ("阿杰", "下午见，记得把 GitHub 仓库链接发群里。"),
    ("小明", "登录用的是 SADD 做原子占位，10 个并发只成功 1 个。"),
    ("小红", "账号表里确实只有一行，这个结果可以写进报告。"),
    ("阿杰", "消息热窗口用 LTRIM 控制在 200 条，发 300 条也不会涨。"),
    ("小明", "那 MySQL 里还能查到更早的消息吗？"),
    ("阿杰", "可以，历史页直接按主键游标查，不经过 Redis。"),
    ("小红", "归档线程每 0.5 秒跑一次，实测延迟半秒左右。"),
    ("小明", "Redis 被清空的情况呢？"),
    ("阿杰", "先登录，再读首屏，就会从 MySQL 回填最近 200 条。"),
    ("小红", "昵称集合和热窗口都能用脚本重建，对账差异是 0。"),
    ("小明", "在线状态和令牌属于易失数据，重建不了也正常。"),
    ("阿杰", "对，重新登录一次就可以了。"),
    ("小红", "我把答疑的几个问题也整理到文档里了。"),
    ("小明", "架构图记得画上视图层、实时服务层和持久服务层。"),
    ("阿杰", "还有旁路缓存和写后异步归档两条路径。"),
    ("小红", "好的，我晚上再核对一遍报告里的数字。"),
    ("小明", "测试数据别造假，老师会抽查脚本的。"),
    ("阿杰", "都是实际跑出来的，JSON 结果已经存到 docs 下了。"),
    ("小红", "那今天先把仓库提交到第六次。"),
    ("小明", "提交信息按 feat、fix、docs 前缀写，比较规范。"),
    ("阿杰", "没问题，下午答辩见。"),
]


def reset_data():
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM audit_log")
            cur.execute("DELETE FROM message")
            cur.execute("DELETE FROM account")
    finally:
        conn.close()
    r.flushdb()


def main():
    reset_data()
    sessions = {}
    for nickname, content in DEMO:
        if nickname not in sessions:
            session = requests.Session()
            resp = session.post(
                BASE + "/login", data={"nickname": nickname},
                allow_redirects=False, timeout=10,
            )
            if resp.status_code != 302:
                print("登录失败：", nickname, resp.status_code)
                return 1
            sessions[nickname] = session
        resp = sessions[nickname].post(
            BASE + "/api/send", json={"content": content}, timeout=10
        )
        if resp.status_code != 200:
            print("发送失败：", content, resp.status_code, resp.text)
            return 1
        time.sleep(0.15)

    time.sleep(2)  # 等归档 Worker 落库
    # 让“小明”下线，方便截图脚本用该昵称重新登录（在线列表仍保留小红、阿杰）
    sessions["小明"].post(BASE + "/logout", allow_redirects=False, timeout=10)
    print("演示数据已生成：%d 条消息，%d 个在线用户" % (len(DEMO), len(sessions) - 1))
    print("在线：", "、".join(["小红", "阿杰"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

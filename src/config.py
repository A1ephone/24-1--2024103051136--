"""项目配置。

所有可变参数优先从环境变量读取；如果项目根目录存在 .env 文件，
则先加载 .env（不覆盖已有的环境变量）。这样口令不会写进代码。
"""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_dotenv(path):
    """一个极简的 .env 读取器，只支持 KEY=VALUE 和 # 注释。"""
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key.strip(), value)


_load_dotenv(os.path.join(BASE_DIR, ".env"))


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


# ---------------- MySQL（权威持久层） ----------------
MYSQL_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
    "port": _env_int("MYSQL_PORT", 3306),
    "user": os.environ.get("MYSQL_USER", "chat"),
    "password": os.environ.get("MYSQL_PASSWORD", ""),
    "database": os.environ.get("MYSQL_DB", "chatroom"),
    "charset": "utf8mb4",
}

# ---------------- Redis（实时缓存与状态层） ----------------
REDIS_CONFIG = {
    "host": os.environ.get("REDIS_HOST", "127.0.0.1"),
    "port": _env_int("REDIS_PORT", 6379),
    "db": _env_int("REDIS_DB", 0),
}

# ---------------- 业务参数 ----------------
SECRET_KEY = os.environ.get("SECRET_KEY", "chatroom-demo-secret")
HOT_LIMIT = 200            # Redis 热消息窗口最多保留 200 条
PAGE_SIZE = 20             # 历史消息每页 20 条
FIRST_SCREEN = 20          # 聊天室首屏显示 20 条
SESSION_TTL = 30 * 60      # 会话 30 分钟无操作过期
ONLINE_TIMEOUT = 10 * 60   # 10 分钟无活动视为离线
FLOOD_WINDOW = 120         # 同一昵称 120 秒内不能发送相同内容
MESSAGE_MAX = 500          # 单条消息最多 500 字
NICK_MAX = 32              # 昵称 1~32 个字符
ARCHIVE_BATCH = 100        # 归档 Worker 每批最多取 100 条
ARCHIVE_INTERVAL = 0.5     # 归档轮询间隔（秒）
COOKIE_NAME = "chat_token"

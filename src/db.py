"""MySQL 访问层：只负责建连接，具体 SQL 放在 services/persistence.py。"""
import pymysql
from pymysql.cursors import DictCursor

from src.config import MYSQL_CONFIG


def connect(timeout=2):
    """新建一条 MySQL 连接。50 人聊天室并发很低，按请求建连接足够。"""
    return pymysql.connect(
        host=MYSQL_CONFIG["host"],
        port=MYSQL_CONFIG["port"],
        user=MYSQL_CONFIG["user"],
        password=MYSQL_CONFIG["password"],
        database=MYSQL_CONFIG["database"],
        charset=MYSQL_CONFIG["charset"],
        cursorclass=DictCursor,
        autocommit=True,
        connect_timeout=timeout,
        read_timeout=5,
        write_timeout=5,
    )

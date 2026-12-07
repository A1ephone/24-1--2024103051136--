"""初始化数据库：执行 sql/schema.sql。

默认用 root 连接（因为脚本里包含 CREATE DATABASE），可以通过环境变量
MYSQL_ADMIN_USER / MYSQL_ADMIN_PASSWORD 指定管理员账号。

用法：python scripts/init_db.py
"""
import os
import sys

import pymysql

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.config import MYSQL_CONFIG  # noqa: E402


def main():
    sql_path = os.path.join(ROOT, "sql", "schema.sql")
    with open(sql_path, "r", encoding="utf-8") as f:
        lines = [line for line in f if not line.strip().startswith("--")]
    statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]

    conn = pymysql.connect(
        host=MYSQL_CONFIG["host"],
        port=MYSQL_CONFIG["port"],
        user=os.environ.get("MYSQL_ADMIN_USER", "root"),
        password=os.environ.get("MYSQL_ADMIN_PASSWORD", ""),
        charset="utf8mb4",
        autocommit=True,
    )
    try:
        with conn.cursor() as cur:
            for statement in statements:
                cur.execute(statement)
            cur.execute("USE chatroom")
            cur.execute("SHOW TABLES")
            tables = [list(row.values())[0] for row in cur.fetchall()]
        print("数据库初始化完成，表：", ", ".join(tables))
    finally:
        conn.close()


if __name__ == "__main__":
    main()

"""开发服务器启动入口：python run.py

在启动 Web 服务前，先启动归档线程和在线清理线程。
"""
import logging

from src.app import create_app
from src.services.archive import start_workers

app = create_app()

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    start_workers()
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)

"""用无头 Chromium 截取运行效果图，供实训报告使用。

前置：Flask 服务已启动，且已执行 python scripts/seed_demo.py。
用法：python scripts/screenshot_demo.py
输出：docs/screenshots/*.png
"""
import os
import sys
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "docs", "screenshots")
BASE = os.environ.get("CHAT_BASE_URL", "http://127.0.0.1:5000")


def build_driver():
    options = Options()
    options.binary_location = "/usr/bin/chromium"
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--hide-scrollbars")
    options.add_argument("--window-size=1440,900")
    options.add_argument("--force-device-scale-factor=1")
    service = Service("/usr/bin/chromedriver")
    driver = webdriver.Chrome(service=service, options=options)
    driver.set_window_size(1440, 900)
    return driver


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    driver = build_driver()
    wait = WebDriverWait(driver, 10)
    try:
        # 1. 登录页
        driver.get(BASE + "/login")
        time.sleep(0.8)
        driver.save_screenshot(os.path.join(OUT_DIR, "01-登录页.png"))

        # 2. 登录进入聊天室
        driver.find_element(By.ID, "nickname").send_keys("小明")
        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        wait.until(EC.url_contains("/chat"))
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".message")))
        time.sleep(1.0)

        # 再发一条自己的消息，截图中可以看到右侧“我”的气泡
        driver.find_element(By.ID, "message-input").send_keys("我这边也准备好了，下午答辩见。")
        driver.find_element(By.ID, "message-input").send_keys(Keys.ENTER)
        time.sleep(1.5)
        driver.save_screenshot(os.path.join(OUT_DIR, "02-聊天室.png"))

        # 3. 历史消息弹窗
        driver.find_element(By.ID, "open-history").click()
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".history-item")))
        time.sleep(0.5)
        driver.save_screenshot(os.path.join(OUT_DIR, "03-历史消息.png"))
        print("截图完成：", OUT_DIR)
    finally:
        driver.quit()


if __name__ == "__main__":
    main()

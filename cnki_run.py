# -*- coding: utf-8 -*-
"""
知网学位论文PDF下载 - 直接运行版
假设Edge已在调试模式运行且已登录
"""

import os
import sys
import time
import random
import urllib.parse

from selenium import webdriver
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException,
    ElementClickInterceptedException, StaleElementReferenceException
)

KEYWORD = "校园二手系统"
DESKTOP_PATH = os.path.join(os.path.expanduser("~"), "Desktop")
DOWNLOAD_DIR = os.path.join(DESKTOP_PATH, "知网下载")
DEBUG_PORT = 9222


def random_sleep(a=1.0, b=3.0):
    time.sleep(random.uniform(a, b))


def is_login_page(driver):
    """更精确的登录页检测 - 只检查URL"""
    try:
        url = driver.current_url.lower()
        # 只检查明确的登录页URL
        login_urls = ["fsso.cnki.net", "login.cnki.net", "my.cnki.net/login"]
        for indicator in login_urls:
            if indicator in url:
                return True
    except Exception:
        pass
    return False


def wait_login_if_needed(driver, max_wait=180):
    """如果在登录页，等待用户登录完成"""
    if not is_login_page(driver):
        return

    print("\n  ★★★ 检测到登录页面，请在浏览器中登录 ★★★")
    print("  脚本自动等待中...")

    end_time = time.time() + max_wait
    while time.time() < end_time:
        time.sleep(3)
        if not is_login_page(driver):
            print("  ★ 登录成功，继续!")
            random_sleep(2, 3)
            return
    print("  [!] 等待超时，继续尝试...")


def connect():
    options = EdgeOptions()
    options.debugger_address = f"127.0.0.1:{DEBUG_PORT}"
    driver = webdriver.Edge(options=options)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
    })
    try:
        driver.execute_cdp_cmd("Browser.setDownloadBehavior", {
            "behavior": "allow", "downloadPath": DOWNLOAD_DIR
        })
    except Exception:
        driver.execute_cdp_cmd("Page.setDownloadBehavior", {
            "behavior": "allow", "downloadPath": DOWNLOAD_DIR
        })
    return driver


def download_one(driver, article_url, article_title, index, existing_files):
    """下载单篇论文"""
    print(f"\n[{index}] {article_title}")

    # 打开文章页
    driver.get(article_url)
    random_sleep(4, 6)

    # 检查登录
    wait_login_if_needed(driver)

    # 找PDF按钮并点击
    pdf_clicked = False
    for sel in ["a#pdfDown", "a.btn-dlpdf", "li.btn-dlpdf a", "a[id*='pdfDown']", "#btn-pdf"]:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, sel)
            if btn and btn.is_displayed():
                driver.execute_script(
                    "arguments[0].scrollIntoView({behavior:'smooth',block:'center'});", btn)
                random_sleep(1, 2)
                try:
                    btn.click()
                except ElementClickInterceptedException:
                    driver.execute_script("arguments[0].click();", btn)
                pdf_clicked = True
                print(f"  [+] PDF按钮点击成功")
                break
        except (NoSuchElementException, StaleElementReferenceException):
            continue

    if not pdf_clicked:
        for xp in ["//a[contains(text(),'PDF')]", "//a[contains(@id,'pdf')]",
                   "//a[contains(@href,'pdf') or contains(@href,'PDF')]"]:
            try:
                btn = driver.find_element(By.XPATH, xp)
                if btn and btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    pdf_clicked = True
                    print(f"  [+] PDF按钮点击成功")
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

    if not pdf_clicked:
        for sel in ["a#cajDown", "a.btn-dlcaj", "li.btn-dlcaj a"]:
            try:
                btn = driver.find_element(By.CSS_SELECTOR, sel)
                if btn and btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    pdf_clicked = True
                    print(f"  [+] CAJ按钮点击成功")
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

    if not pdf_clicked:
        print(f"  [x] 未找到下载按钮")
        return False

    # 等待新窗口
    random_sleep(4, 6)
    handles = driver.window_handles

    if len(handles) > 1:
        # 切到最新窗口
        driver.switch_to.window(handles[-1])
        random_sleep(2, 3)

        # 检查是否是登录页
        wait_login_if_needed(driver)

        # 如果是PDF预览页，找保存按钮
        current_url = driver.current_url
        print(f"  [*] 新窗口: {current_url[:70]}...")

        for sel in ["a#savepdf", "#pdfDown", "a[id*='save']", "a[id*='down']"]:
            try:
                btn = driver.find_element(By.CSS_SELECTOR, sel)
                if btn and btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    print(f"  [+] 保存按钮点击")
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

        # 等一下让下载开始
        random_sleep(3, 5)

        # 关闭新窗口
        try:
            driver.execute_script("window.close();")
        except Exception:
            pass
        random_sleep(1, 2)
        driver.switch_to.window(handles[0])

    # 等待文件下载
    print(f"  [*] 等待下载完成...")
    end_time = time.time() + 45
    while time.time() < end_time:
        current = set(os.listdir(DOWNLOAD_DIR))
        new_files = current - existing_files
        done = [f for f in new_files if not f.endswith(('.crdownload', '.tmp', '.partial'))]
        if done:
            for f in done:
                size = os.path.getsize(os.path.join(DOWNLOAD_DIR, f)) / 1024
                print(f"  [+] 完成: {f} ({size:.0f}KB)")
            return True
        time.sleep(2)

    print(f"  [!] 等待超时")
    return False


def main():
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    print("=" * 55)
    print(f"  知网学位论文下载 | 关键词: {KEYWORD}")
    print(f"  保存到: {DOWNLOAD_DIR}")
    print("=" * 55)

    # 连接已有Edge
    print("\n[1] 连接Edge...")
    driver = connect()
    driver.implicitly_wait(10)
    print("[+] 已连接")

    # 关闭多余标签页
    handles = driver.window_handles
    if len(handles) > 1:
        for h in handles[1:]:
            try:
                driver.switch_to.window(h)
                driver.execute_script("window.close();")
            except Exception:
                pass
            random_sleep(0.3, 0.5)
        driver.switch_to.window(handles[0])
        random_sleep(1, 2)

    # 搜索
    print("\n[2] 搜索学位论文...")
    encoded_kw = urllib.parse.quote(KEYWORD)
    url = f"https://kns.cnki.net/kns8s/search?classid=YSTT4HG0&kw={encoded_kw}&korder=SU&scope=CDMD"
    driver.get(url)
    random_sleep(5, 7)

    # 检查登录
    wait_login_if_needed(driver)

    # 如果登录后需要重新搜索
    if "search" not in driver.current_url:
        driver.get(url)
        random_sleep(5, 7)

    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "table.result-table-list, .result-table-list, #gridTable")
            )
        )
        print("[+] 搜索结果已加载")
    except TimeoutException:
        print("[!] 加载超时，继续...")

    # 获取文章
    print("\n[3] 获取文章列表...")
    random_sleep(2, 3)
    links = []
    for sel in ["table.result-table-list tbody tr td.name a.fz14",
                "table.result-table-list tbody tr td.name a",
                ".result-table-list .name a", "a.fz14"]:
        links = driver.find_elements(By.CSS_SELECTOR, sel)
        if links:
            break

    articles = []
    for i, link in enumerate(links[:3]):
        try:
            title = link.text.strip()
            href = link.get_attribute("href")
            if title and href:
                articles.append({"title": title, "url": href})
                print(f"  [{i+1}] {title}")
        except StaleElementReferenceException:
            continue

    if not articles:
        print("[!] 未找到文章!")
        sys.exit(1)

    # 下载
    print(f"\n[4] 开始下载 {len(articles)} 篇...")
    existing_files = set(os.listdir(DOWNLOAD_DIR))
    success = 0

    for i, art in enumerate(articles, 1):
        result = download_one(driver, art["url"], art["title"], i, existing_files)
        if result:
            success += 1
            # 更新已有文件列表
            existing_files = set(os.listdir(DOWNLOAD_DIR))
        if i < len(articles):
            wait_sec = random.uniform(6, 12)
            print(f"\n  等待 {wait_sec:.0f}s...")
            time.sleep(wait_sec)

    # 结果
    print(f"\n{'='*55}")
    print(f"完成! {success}/{len(articles)} 篇下载成功")
    print(f"文件位置: {DOWNLOAD_DIR}")
    all_files = [f for f in os.listdir(DOWNLOAD_DIR) if not f.endswith(('.crdownload', '.tmp', '.partial'))]
    for f in all_files:
        size = os.path.getsize(os.path.join(DOWNLOAD_DIR, f)) / 1024
        print(f"  - {f} ({size:.0f}KB)")
    print("=" * 55)


if __name__ == "__main__":
    main()

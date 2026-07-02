# -*- coding: utf-8 -*-
"""
知网学位论文PDF下载 - 下载前3篇
关键词可修改，遇到登录自动等待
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
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException,
    ElementClickInterceptedException, StaleElementReferenceException
)

KEYWORD = "电影推荐系统"
DESKTOP_PATH = os.path.join(os.path.expanduser("~"), "Desktop")
DOWNLOAD_DIR = os.path.join(DESKTOP_PATH, "知网下载")
DEBUG_PORT = 9222


def random_sleep(a=1.0, b=3.0):
    time.sleep(random.uniform(a, b))


def is_login_page(url):
    url = url.lower()
    return "fsso.cnki.net" in url or "login.cnki.net" in url


def wait_login(driver, max_wait=180):
    """等待登录完成"""
    print("  ★ 检测到登录页，等待登录...")
    for _ in range(max_wait // 3):
        time.sleep(3)
        if not is_login_page(driver.current_url):
            print("  ★ 登录成功!")
            random_sleep(2, 3)
            return True
    print("  [!] 登录等待超时")
    return False


def main():
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    print(f"{'='*55}")
    print(f"  知网学位论文下载 | 关键词: {KEYWORD}")
    print(f"  保存到: {DOWNLOAD_DIR}")
    print(f"{'='*55}")

    # 连接
    print("\n[1] 连接Edge...")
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
    driver.implicitly_wait(10)
    print("  已连接")

    # 关闭多余标签
    handles = driver.window_handles
    main_h = handles[0]
    for h in handles[1:]:
        try:
            driver.switch_to.window(h)
            driver.execute_script("window.close();")
        except Exception:
            pass
    random_sleep(0.5, 1)
    driver.switch_to.window(main_h)

    # 搜索
    print(f"\n[2] 搜索: {KEYWORD}")
    encoded_kw = urllib.parse.quote(KEYWORD)
    search_url = f"https://kns.cnki.net/kns8s/search?classid=YSTT4HG0&kw={encoded_kw}&korder=SU&scope=CDMD"
    driver.get(search_url)
    random_sleep(5, 7)

    if is_login_page(driver.current_url):
        wait_login(driver)
        driver.get(search_url)
        random_sleep(5, 7)

    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "table.result-table-list, .result-table-list")
            )
        )
        print("  结果已加载")
    except TimeoutException:
        print("  加载超时")
        sys.exit(1)

    # 获取文章列表
    print("\n[3] 获取文章...")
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
        print("  未找到文章!")
        sys.exit(1)

    # 下载每篇
    print(f"\n[4] 开始下载 {len(articles)} 篇...")
    existing_files = set(os.listdir(DOWNLOAD_DIR))
    success = 0

    for idx, art in enumerate(articles, 1):
        print(f"\n{'─'*50}")
        print(f"[{idx}/{len(articles)}] {art['title']}")

        # 记录当前文件
        before_files = set(os.listdir(DOWNLOAD_DIR))
        before_pdf_handles = set(driver.window_handles)

        # 打开文章
        driver.get(art["url"])
        random_sleep(4, 6)

        if is_login_page(driver.current_url):
            wait_login(driver)
            driver.get(art["url"])
            random_sleep(4, 6)

        # 找PDF按钮
        pdf_clicked = False
        for sel in ["a#pdfDown", "a.btn-dlpdf", "li.btn-dlpdf a", "a[id*='pdfDown']"]:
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
                    print("  [+] PDF按钮点击")
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

        if not pdf_clicked:
            for xp in ["//a[contains(text(),'PDF')]", "//a[contains(@id,'pdf')]"]:
                try:
                    btn = driver.find_element(By.XPATH, xp)
                    if btn and btn.is_displayed():
                        driver.execute_script("arguments[0].click();", btn)
                        pdf_clicked = True
                        print("  [+] PDF按钮点击")
                        break
                except (NoSuchElementException, StaleElementReferenceException):
                    continue

        if not pdf_clicked:
            print("  [x] 未找到PDF按钮")
            continue

        # 等待响应
        random_sleep(5, 7)

        # 处理新窗口
        after_handles = set(driver.window_handles)
        new_handles = after_handles - before_pdf_handles

        if new_handles:
            new_h = list(new_handles)[0]
            driver.switch_to.window(new_h)
            random_sleep(2, 3)
            new_url = driver.current_url
            print(f"  新窗口: {new_url[:70]}...")

            if "edge://downloads" in new_url:
                # Edge下载管理页 - PDF已直接下载
                print("  (下载已触发)")
            elif is_login_page(new_url):
                wait_login(driver)
                random_sleep(3, 5)
            else:
                # PDF预览页，找保存按钮
                for sel in ["a#savepdf", "#pdfDown", "a[id*='save']", "a[id*='down']"]:
                    try:
                        btn = driver.find_element(By.CSS_SELECTOR, sel)
                        if btn and btn.is_displayed():
                            driver.execute_script("arguments[0].click();", btn)
                            print(f"  [+] 保存按钮点击")
                            random_sleep(3, 5)
                            break
                    except (NoSuchElementException, StaleElementReferenceException):
                        continue

            # 关闭新窗口
            try:
                driver.execute_script("window.close();")
            except Exception:
                pass
            random_sleep(1, 2)
            driver.switch_to.window(main_h)

        # 等待文件下载
        print("  等待下载...")
        end_time = time.time() + 45
        downloaded = False
        while time.time() < end_time:
            current = set(os.listdir(DOWNLOAD_DIR))
            new_files = current - before_files
            done = [f for f in new_files if not f.endswith(('.crdownload', '.tmp', '.partial'))]
            if done:
                for f in done:
                    size = os.path.getsize(os.path.join(DOWNLOAD_DIR, f)) / 1024
                    print(f"  [+] 完成: {f} ({size:.0f}KB)")
                downloaded = True
                success += 1
                break
            time.sleep(2)

        if not downloaded:
            print("  [!] 等待超时")

        # 反爬等待
        if idx < len(articles):
            wait_sec = random.uniform(6, 12)
            print(f"\n  反爬等待 {wait_sec:.0f}s...")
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

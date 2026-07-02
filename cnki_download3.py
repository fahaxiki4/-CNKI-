# -*- coding: utf-8 -*-
"""下载第三篇论文 - 基于SpringBoot的校园二手交易系统研究"""

import os
import sys
import time
import random
import subprocess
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

DESKTOP_PATH = os.path.join(os.path.expanduser("~"), "Desktop")
DOWNLOAD_DIR = os.path.join(DESKTOP_PATH, "知网下载")
DEBUG_PORT = 9222


def random_sleep(a=1.0, b=3.0):
    time.sleep(random.uniform(a, b))


def connect():
    options = EdgeOptions()
    options.debugger_address = f"127.0.0.1:{DEBUG_PORT}"
    driver = webdriver.Edge(options=options)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
    })
    driver.execute_cdp_cmd("Page.setDownloadBehavior", {
        "behavior": "allow",
        "downloadPath": DOWNLOAD_DIR
    })
    return driver


def main():
    print("连接已有Edge浏览器...")
    driver = connect()
    driver.implicitly_wait(10)
    print("已连接")

    # 搜索学位论文
    keyword = "校园二手系统"
    encoded_kw = urllib.parse.quote(keyword)
    thesis_url = f"https://kns.cnki.net/kns8s/search?classid=YSTT4HG0&kw={encoded_kw}&korder=SU&scope=CDMD"

    # 先关闭多余标签页，只保留一个
    handles = driver.window_handles
    if len(handles) > 1:
        for h in handles[1:]:
            try:
                driver.switch_to.window(h)
                driver.execute_script("window.close();")
            except Exception:
                pass
            random_sleep(0.5, 1)
        driver.switch_to.window(handles[0])

    print("搜索学位论文...")
    driver.get(thesis_url)
    random_sleep(4, 6)

    # 等待结果
    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "table.result-table-list, .result-table-list, #gridTable")
            )
        )
    except TimeoutException:
        print("搜索结果加载超时")
        sys.exit(1)

    # 获取第三篇文章
    random_sleep(2, 3)
    selectors = [
        "table.result-table-list tbody tr td.name a.fz14",
        "table.result-table-list tbody tr td.name a",
        ".result-table-list .name a",
        "a.fz14",
    ]
    links = []
    for sel in selectors:
        links = driver.find_elements(By.CSS_SELECTOR, sel)
        if links:
            break

    if len(links) < 3:
        print(f"只找到 {len(links)} 篇文章")
        sys.exit(1)

    third = links[2]
    title = third.text.strip()
    url = third.get_attribute("href")
    print(f"第三篇: {title}")
    print(f"URL: {url}")

    # 直接在当前标签页打开（避免多窗口问题）
    original_window = driver.current_window_handle

    # 记录当前下载目录文件
    existing_files = set(os.listdir(DOWNLOAD_DIR)) if os.path.exists(DOWNLOAD_DIR) else set()

    # 打开文章详情页
    driver.get(url)
    random_sleep(4, 6)

    # 找PDF按钮
    pdf_selectors = [
        "a#pdfDown", "a.btn-dlpdf", "li.btn-dlpdf a",
        "a[id*='pdfDown']", "#btn-pdf",
        ".btn-tool a[href*='PDF']", ".btn-tool a[href*='pdf']",
    ]
    pdf_clicked = False
    for sel in pdf_selectors:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, sel)
            if btn and btn.is_displayed():
                driver.execute_script(
                    "arguments[0].scrollIntoView({behavior:'smooth',block:'center'});", btn
                )
                random_sleep(1, 2)
                # 获取href，如果有的话直接导航
                href = btn.get_attribute("href")
                if href and "pdf" in href.lower():
                    print(f"  直接导航到PDF链接: {href[:80]}...")
                    driver.execute_script(f"window.open('{href}');")
                    pdf_clicked = True
                    break
                try:
                    btn.click()
                except ElementClickInterceptedException:
                    driver.execute_script("arguments[0].click();", btn)
                pdf_clicked = True
                print("  PDF按钮已点击")
                break
        except (NoSuchElementException, StaleElementReferenceException):
            continue

    if not pdf_clicked:
        # XPath
        xpaths = [
            "//a[contains(text(),'PDF')]",
            "//a[contains(@id,'pdf') or contains(@id,'PDF')]",
            "//a[contains(@href,'pdf') or contains(@href,'PDF')]",
        ]
        for xp in xpaths:
            try:
                btn = driver.find_element(By.XPATH, xp)
                if btn and btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    pdf_clicked = True
                    print("  PDF按钮已点击 (XPath)")
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

    if not pdf_clicked:
        print("  未找到PDF按钮，尝试CAJ...")
        for sel in ["a#cajDown", "a.btn-dlcaj", "li.btn-dlcaj a"]:
            try:
                btn = driver.find_element(By.CSS_SELECTOR, sel)
                if btn and btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    pdf_clicked = True
                    print("  CAJ按钮已点击")
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

    if pdf_clicked:
        print("  等待下载...")
        # 等待文件出现
        timeout = 45
        end_time = time.time() + timeout
        while time.time() < end_time:
            if os.path.exists(DOWNLOAD_DIR):
                current = set(os.listdir(DOWNLOAD_DIR))
                new_files = current - existing_files
                # 过滤掉临时文件
                done_files = [f for f in new_files if not f.endswith(('.crdownload', '.tmp', '.partial'))]
                if done_files:
                    for f in done_files:
                        size = os.path.getsize(os.path.join(DOWNLOAD_DIR, f)) / 1024
                        print(f"  下载完成: {f} ({size:.0f}KB)")
                    break
            time.sleep(2)
        else:
            # 检查是否有正在下载的文件
            if os.path.exists(DOWNLOAD_DIR):
                current = set(os.listdir(DOWNLOAD_DIR))
                new_files = current - existing_files
                if new_files:
                    print(f"  文件可能仍在下载: {new_files}")
                else:
                    print("  下载超时，未检测到新文件")
    else:
        print("  下载失败 - 未找到任何下载按钮")

    # 最终列出所有文件
    print(f"\n{'='*50}")
    print(f"下载目录: {DOWNLOAD_DIR}")
    if os.path.exists(DOWNLOAD_DIR):
        files = [f for f in os.listdir(DOWNLOAD_DIR) if not f.endswith(('.crdownload', '.tmp', '.partial'))]
        print(f"共 {len(files)} 个文件:")
        for f in files:
            size = os.path.getsize(os.path.join(DOWNLOAD_DIR, f)) / 1024
            print(f"  - {f} ({size:.0f}KB)")
    print("=" * 50)


if __name__ == "__main__":
    main()

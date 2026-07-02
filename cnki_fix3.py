# -*- coding: utf-8 -*-
"""
下载第三篇论文 - 修复版
知网PDF下载流程：点击PDF按钮 -> 打开PDF预览页(新窗口) -> 在预览页点击下载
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
    # 使用Browser.setDownloadBehavior代替Page版本（更可靠）
    try:
        driver.execute_cdp_cmd("Browser.setDownloadBehavior", {
            "behavior": "allow",
            "downloadPath": DOWNLOAD_DIR
        })
    except Exception:
        driver.execute_cdp_cmd("Page.setDownloadBehavior", {
            "behavior": "allow",
            "downloadPath": DOWNLOAD_DIR
        })
    return driver


def main():
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    existing_files = set(os.listdir(DOWNLOAD_DIR))

    print("连接Edge...")
    driver = connect()
    driver.implicitly_wait(10)
    print("已连接")

    # 搜索
    keyword = "校园二手系统"
    encoded_kw = urllib.parse.quote(keyword)
    thesis_url = f"https://kns.cnki.net/kns8s/search?classid=YSTT4HG0&kw={encoded_kw}&korder=SU&scope=CDMD"

    # 关闭多余标签
    handles = driver.window_handles
    main_handle = handles[0]
    for h in handles[1:]:
        try:
            driver.switch_to.window(h)
            driver.execute_script("window.close();")
        except Exception:
            pass
    random_sleep(1, 2)
    driver.switch_to.window(main_handle)

    print("搜索...")
    driver.get(thesis_url)
    random_sleep(5, 7)

    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "table.result-table-list, .result-table-list")
            )
        )
    except TimeoutException:
        print("搜索超时")
        sys.exit(1)

    # 获取第三篇
    random_sleep(2, 3)
    links = driver.find_elements(By.CSS_SELECTOR, "table.result-table-list tbody tr td.name a.fz14")
    if not links:
        links = driver.find_elements(By.CSS_SELECTOR, "table.result-table-list tbody tr td.name a")
    if not links:
        links = driver.find_elements(By.CSS_SELECTOR, "a.fz14")

    if len(links) < 3:
        print(f"只找到{len(links)}篇")
        sys.exit(1)

    title = links[2].text.strip()
    url = links[2].get_attribute("href")
    print(f"第三篇: {title}")

    # 记录当前窗口
    before_handles = set(driver.window_handles)

    # 打开文章详情
    driver.get(url)
    random_sleep(4, 6)

    # 记录点击PDF前的窗口
    before_pdf_handles = set(driver.window_handles)

    # 找并点击PDF按钮
    pdf_clicked = False
    pdf_selectors = [
        "a#pdfDown", "a.btn-dlpdf", "li.btn-dlpdf a",
        "a[id*='pdfDown']", "#btn-pdf",
    ]
    for sel in pdf_selectors:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, sel)
            if btn and btn.is_displayed():
                driver.execute_script(
                    "arguments[0].scrollIntoView({behavior:'smooth',block:'center'});", btn
                )
                random_sleep(1, 2)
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
        xpaths = ["//a[contains(text(),'PDF')]", "//a[contains(@id,'pdf')]"]
        for xp in xpaths:
            try:
                btn = driver.find_element(By.XPATH, xp)
                if btn and btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    pdf_clicked = True
                    print("  PDF按钮已点击(XPath)")
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

    if not pdf_clicked:
        print("  未找到PDF按钮!")
        sys.exit(1)

    # 等待新窗口打开（知网PDF会在新窗口打开预览）
    print("  等待PDF预览页打开...")
    random_sleep(4, 6)

    after_pdf_handles = set(driver.window_handles)
    new_handles = after_pdf_handles - before_pdf_handles

    if new_handles:
        # 切换到PDF预览窗口
        pdf_handle = list(new_handles)[0]
        driver.switch_to.window(pdf_handle)
        print(f"  已切换到PDF预览窗口")
        random_sleep(3, 5)

        # 打印当前URL用于调试
        current_url = driver.current_url
        print(f"  当前URL: {current_url[:100]}...")

        # 在PDF预览页找下载/保存按钮
        save_selectors = [
            "a#savepdf", "a.savepdf", "#pdfDown",
            "a[id*='save']", "a[id*='down']", "a[id*='Save']",
            "button[id*='save']", "button[id*='down']",
            "#btnSavePdf", "#btnDown", ".pdf-save",
            "a.btn-save", "#savePdf",
        ]

        save_clicked = False
        for sel in save_selectors:
            try:
                btn = driver.find_element(By.CSS_SELECTOR, sel)
                if btn and btn.is_displayed():
                    driver.execute_script("arguments[0].click();", btn)
                    save_clicked = True
                    print(f"  保存按钮已点击: {sel}")
                    break
            except (NoSuchElementException, StaleElementReferenceException):
                continue

        if not save_clicked:
            # XPath尝试
            save_xpaths = [
                "//a[contains(text(),'下载')]",
                "//a[contains(text(),'保存')]",
                "//button[contains(text(),'下载')]",
                "//a[contains(@id,'save') or contains(@id,'Save')]",
                "//a[contains(@id,'down') or contains(@id,'Down')]",
                "//a[contains(@class,'save') or contains(@class,'down')]",
            ]
            for xp in save_xpaths:
                try:
                    btn = driver.find_element(By.XPATH, xp)
                    if btn and btn.is_displayed():
                        driver.execute_script("arguments[0].click();", btn)
                        save_clicked = True
                        print(f"  保存按钮已点击(XPath): {xp}")
                        break
                except (NoSuchElementException, StaleElementReferenceException):
                    continue

        if not save_clicked:
            # 如果是直接的PDF URL，尝试用CDP下载
            if "pdf" in current_url.lower() or "download" in current_url.lower():
                print("  PDF页面可能已经在加载，尝试通过JS触发保存...")
                try:
                    # 尝试用fetch下载
                    driver.execute_script(f"""
                        var a = document.createElement('a');
                        a.href = window.location.href;
                        a.download = '{title}.pdf';
                        document.body.appendChild(a);
                        a.click();
                        document.body.removeChild(a);
                    """)
                    save_clicked = True
                    print("  JS下载触发")
                except Exception as e:
                    print(f"  JS下载失败: {e}")

            if not save_clicked:
                # 列出页面上所有可点击元素帮助调试
                print("  未找到保存按钮，列出页面元素...")
                try:
                    all_links = driver.find_elements(By.TAG_NAME, "a")
                    for link in all_links[:20]:
                        text = link.text.strip()
                        href = link.get_attribute("href") or ""
                        id_attr = link.get_attribute("id") or ""
                        if text or id_attr:
                            print(f"    <a id='{id_attr}' href='{href[:50]}'>{text}</a>")
                except Exception:
                    pass

                try:
                    all_btns = driver.find_elements(By.TAG_NAME, "button")
                    for btn in all_btns[:10]:
                        text = btn.text.strip()
                        id_attr = btn.get_attribute("id") or ""
                        if text or id_attr:
                            print(f"    <button id='{id_attr}'>{text}</button>")
                except Exception:
                    pass
    else:
        # 没有新窗口 - PDF可能直接下载了
        print("  没有新窗口打开，PDF可能直接下载中...")

    # 等待文件下载
    print("  等待文件下载...")
    timeout = 60
    end_time = time.time() + timeout
    while time.time() < end_time:
        current_files = set(os.listdir(DOWNLOAD_DIR))
        new_files = current_files - existing_files
        done_files = [f for f in new_files if not f.endswith(('.crdownload', '.tmp', '.partial'))]
        if done_files:
            for f in done_files:
                size = os.path.getsize(os.path.join(DOWNLOAD_DIR, f)) / 1024
                print(f"  下载完成: {f} ({size:.0f}KB)")
            break
        time.sleep(2)
    else:
        current_files = set(os.listdir(DOWNLOAD_DIR))
        new_files = current_files - existing_files
        if new_files:
            print(f"  文件可能仍在下载: {new_files}")
        else:
            print("  下载超时")

    # 最终结果
    print(f"\n{'='*50}")
    print(f"下载目录: {DOWNLOAD_DIR}")
    all_files = [f for f in os.listdir(DOWNLOAD_DIR) if not f.endswith(('.crdownload', '.tmp', '.partial'))]
    print(f"共 {len(all_files)} 个文件:")
    for f in all_files:
        size = os.path.getsize(os.path.join(DOWNLOAD_DIR, f)) / 1024
        print(f"  - {f} ({size:.0f}KB)")
    print("=" * 50)


if __name__ == "__main__":
    main()
